"""Packages in a git submodule: the commands, briefs and checks of hone work in the repository that owns each file.

Every test builds real repositories: a main one, `shop`, with a package in the git submodule `packages/engine`.
"""

import json
import subprocess

from hone import brief, plancheck, repos
from support import TempHomeCase, git
from test_brief import CODER_REPORT, PLAN, PROGRESS, REQUIREMENTS, REVIEW_REPORT, event

FILE_PROTOCOL = ("-c", "protocol.file.allow=always")
CONFIG = {
    "packages": [
        {"name": "engine", "path": "packages/engine", "skill": "engine"},
        {"name": "api", "path": "packages/api", "skill": "api"},
    ]
}


class SubmoduleCase(TempHomeCase):
    def setUp(self):
        super().setUp()
        engine = self.make_repo("engine-src")
        (engine / "notes").mkdir()
        (engine / "notes" / "store.py").write_text("text = raw.strip()\n", encoding="utf-8")
        (engine / "notes" / "old.py").write_text("OLD = 1\n", encoding="utf-8")
        git("add", "-A", cwd=engine)
        git("commit", "-qm", "notes", cwd=engine)
        self.engine_src = engine

        self.root = self.make_repo("shop")
        (self.root / "packages" / "api").mkdir(parents=True)
        (self.root / "packages" / "api" / "notes.py").write_text("NOTES = []\n", encoding="utf-8")
        git(*FILE_PROTOCOL, "submodule", "add", "-q", str(engine), "packages/engine", cwd=self.root)
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "hone.json").write_text(json.dumps(CONFIG), encoding="utf-8")
        git("add", "-A", cwd=self.root)
        git("commit", "-qm", "packages", cwd=self.root)
        self.sub = self.root / "packages" / "engine"

    def changes(self, *args, cwd=None):
        result = self.hone("changes", *args, cwd=cwd or self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def edit_both(self):
        """An edited, a new and a deleted file in the submodule, and an edited file of the main repository."""
        (self.sub / "notes" / "store.py").write_text("text = raw\n", encoding="utf-8")
        (self.sub / "notes" / "verbatim.py").write_text("KEEP = True\n", encoding="utf-8")
        (self.sub / "notes" / "old.py").unlink()
        (self.root / "packages" / "api" / "notes.py").write_text("NOTES = [1]\n", encoding="utf-8")


class RepositoriesTest(SubmoduleCase):
    def test_finds_the_repository_that_owns_a_path(self):
        self.assertEqual(repos.submodules(self.root), ["packages/engine"])
        self.assertEqual(
            repos.owner(self.root, "packages/engine/notes/store.py"), ("packages/engine", "notes/store.py")
        )
        self.assertEqual(repos.owner(self.root, "packages/engine"), ("packages/engine", "."))
        self.assertEqual(repos.owner(self.root, "packages/engineering/x.py"), ("", "packages/engineering/x.py"))
        self.assertEqual(repos.git_root(self.root, "packages/api"), ".")
        self.assertEqual(repos.main_root(self.sub / "notes"), self.root)

    def test_config_names_each_packages_git_root_also_from_inside_the_submodule(self):
        for cwd in (self.root, self.sub / "notes"):
            result = self.hone("config", cwd=cwd)
            self.assertEqual(result.returncode, 0, result.stderr)
            roots = {p["name"]: p["git_root"] for p in json.loads(result.stdout.split("\n\n")[0])["packages"]}
            self.assertEqual(roots, {"engine": "packages/engine", "api": "."})

    def test_changes_lists_the_files_of_every_repository_from_the_main_one(self):
        self.edit_both()
        expected = [
            "packages/api/notes.py",
            "packages/engine/notes/old.py",
            "packages/engine/notes/store.py",
            "packages/engine/notes/verbatim.py",
        ]
        for cwd in (self.root, self.sub):  # the same answer from inside the submodule
            self.assertEqual(sorted(self.changes(cwd=cwd)), expected)
        self.assertNotIn("packages/engine", self.changes())

    def test_stage_adds_each_file_in_its_own_repository(self):
        self.edit_both()
        paths = ["packages/engine/notes/store.py", "packages/engine/notes/verbatim.py", "packages/engine/notes/old.py"]
        result = self.hone("stage", *paths, "packages/api/notes.py", cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.changes(), [])
        self.assertEqual(sorted(self.changes("--staged")), sorted([*paths, "packages/api/notes.py"]))
        self.assertEqual(
            git("diff", "--cached", "--name-status", cwd=self.sub).split(),
            ["D", "notes/old.py", "M", "notes/store.py", "A", "notes/verbatim.py"],
        )
        failed = self.hone("stage", "packages/engine/notes/none.py", cwd=self.root)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("git add in the submodule packages/engine failed", failed.stderr)

    def test_all_reports_a_submodule_that_moved_and_the_files_changed_in_it(self):
        self.assertEqual(self.changes("--all"), [])
        (self.sub / "notes" / "store.py").write_text("text = raw\n", encoding="utf-8")
        git("commit", "-qam", "moved", cwd=self.sub)  # the submodule's checkout leaves its recorded commit
        (self.sub / "notes" / "verbatim.py").write_text("KEEP = True\n", encoding="utf-8")
        self.assertEqual(self.changes("--all"), [" M packages/engine", "?? packages/engine/notes/verbatim.py"])

    def test_a_worktree_of_the_main_repository_works_the_same(self):
        tree = self.tmp / "shop-feature"
        git("worktree", "add", "-q", "-b", "feature", str(tree), cwd=self.root)
        git(*FILE_PROTOCOL, "submodule", "update", "-q", "--init", cwd=tree)
        (tree / "packages" / "engine" / "notes" / "store.py").write_text("text = raw\n", encoding="utf-8")
        self.assertEqual(self.changes(cwd=tree / "packages" / "engine"), ["packages/engine/notes/store.py"])
        self.assertEqual(self.hone("stage", "packages/engine/notes/store.py", cwd=tree).returncode, 0)
        self.assertEqual(self.changes("--staged", cwd=tree), ["packages/engine/notes/store.py"])
        self.assertEqual(self.changes(), [])  # the main checkout is untouched

    def test_a_package_in_a_nested_submodule_is_refused(self):
        inner = self.make_repo("inner-src")
        git(*FILE_PROTOCOL, "submodule", "add", "-q", str(inner), "vendor/inner", cwd=self.sub)
        config = {"packages": [{"name": "inner", "path": "packages/engine/vendor/inner"}]}
        (self.root / ".claude" / "hone.json").write_text(json.dumps(config), encoding="utf-8")
        result = self.hone("config", cwd=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("a submodule of the submodule packages/engine: hone supports one level", result.stderr)
        self.assertIn("a submodule of the submodule packages/engine", self.hone("doctor", cwd=self.root).stdout)

    def test_doctor_names_a_submodule_that_is_not_checked_out(self):
        clone = self.tmp / "shop-clone"
        git("clone", "-q", str(self.root), str(clone), cwd=self.tmp)
        out = self.hone("doctor", cwd=clone).stdout
        self.assertIn("package engine: its path packages/engine lies in the git submodule packages/engine, which", out)
        self.assertIn("git submodule update --init packages/engine", out)


class SubmoduleBriefTest(SubmoduleCase):
    def setUp(self):
        super().setUp()
        plans = self.root / "plans"
        plans.mkdir()
        (plans / "implementation-plan.md").write_text(PLAN, encoding="utf-8")
        (plans / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
        (plans / "progress.md").write_text(PROGRESS, encoding="utf-8")

    def log(self, *events):
        lines = "".join(json.dumps(e) + "\n" for e in events)
        (self.root / "plans" / "events.jsonl").write_text(lines, encoding="utf-8")

    def test_reviews_see_the_changes_inside_the_submodule(self):
        (self.sub / "notes" / "store.py").write_text("text = raw.strip()\nkept = 1\n", encoding="utf-8")
        self.log(event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}))
        first = brief.build("review", "S1", self.root)
        self.assertIn("## The package's git repository", first)
        self.assertIn("Run git for these files with `git -C packages/engine`", first)
        self.assertNotIn("## Changes since the last review", first)

        self.log(
            event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}),
            event("review", "S1", REVIEW_REPORT, {"VERDICT": "CHANGES_REQUESTED"}),
            event("fix", "S1", CODER_REPORT, {"STATUS": "DONE"}),
        )
        (self.sub / "notes" / "store.py").write_text("text = raw\nkept = 1\n", encoding="utf-8")
        (self.sub / "notes" / "verbatim.py").write_text("KEEP = True\n", encoding="utf-8")
        (self.sub / "notes" / "old.py").unlink()
        diff = brief.build("review", "S1", self.root).split("## Changes since the last review")[1]
        self.assertIn("--- a/packages/engine/notes/store.py\n+++ b/packages/engine/notes/store.py", diff)
        self.assertIn("-text = raw.strip()\n+text = raw\n", diff)
        self.assertIn("+++ b/packages/engine/notes/verbatim.py\n@@ -0,0 +1 @@\n+KEEP = True", diff)
        self.assertIn("--- a/packages/engine/notes/old.py\n+++ /dev/null", diff)
        self.assertNotIn("+kept = 1", diff)  # reviewed already
        for repo in (self.root, self.sub):  # neither index changes
            self.assertEqual(git("diff", "--cached", "--name-only", cwd=repo), "")

    def test_a_package_of_the_main_repository_gets_no_note(self):
        self.assertNotIn("## The package's git repository", brief.build("implement", "S2", self.root))

    def test_check_plan_refuses_a_git_command_that_names_a_file_inside_the_submodule(self):
        def problems(done_when):
            text = PLAN.replace("- **Done when:** `uv run pytest tests/test_store.py`", f"- **Done when:** {done_when}")
            (self.root / "plans" / "implementation-plan.md").write_text(text, encoding="utf-8")
            return [p for p in plancheck.check(self.root)[0] if "git submodule" in p]

        [problem] = problems("`git diff --exit-code HEAD -- packages/engine/notes/store.py` prints nothing")
        self.assertEqual(
            problem,
            "S1: Done when `git diff --exit-code HEAD -- packages/engine/notes/store.py` names"
            " packages/engine/notes/store.py, inside the git submodule packages/engine, from the main repository,"
            " where git does not see that file. Run it there: `git -C packages/engine …` with the path relative to"
            " packages/engine (notes/store.py).",
        )
        self.assertEqual(problems("`git -C packages/engine diff --exit-code HEAD -- notes/store.py`"), [])
        self.assertEqual(problems("`git diff --exit-code HEAD -- packages/api/notes.py`"), [])

    def test_ignored_asks_the_repository_that_owns_the_path(self):
        (self.root / ".gitignore").write_text("*.py\n", encoding="utf-8")
        (self.sub / ".gitignore").write_text("logs\n", encoding="utf-8")
        paths = ["packages/engine/logs/new.py", "packages/engine/notes/new.py", "packages/api/new.py"]
        self.assertEqual(
            repos.ignored(self.root, paths),
            {
                "packages/engine/logs/new.py": ("packages/engine/.gitignore", "1", "logs"),
                "packages/api/new.py": (".gitignore", "1", "*.py"),
            },
        )


class WithoutSubmodulesTest(TempHomeCase):
    def test_changes_and_stage_are_git_diff_ls_files_and_add(self):
        root = self.make_repo()
        (root / "README.md").write_text("# changed\n", encoding="utf-8")
        (root / "new.py").write_text("X = 1\n", encoding="utf-8")
        self.assertEqual(repos.changes(root), ["README.md", "new.py"])
        self.assertEqual(repos.stage(root, ["new.py"]), [])
        self.assertEqual(repos.changes(root, "staged"), ["new.py"])
        self.assertEqual(repos.changes(root, "all"), [" M README.md", "A  new.py"])
        self.assertEqual(
            subprocess.run(
                ["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=True
            ).stdout,
            " M README.md\nA  new.py\n",
        )
