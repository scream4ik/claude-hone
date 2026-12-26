"""`hone runs --holding FILE`: the archived runs on versions of hone that have a rule, whichever version came first."""

import json
import shutil
import subprocess

from support import ROOT, TempHomeCase, git

RULE = "Name a gap in the tests late, and it does not block."
# What each kept version's agents/code-reviewer.md says: the rule came with 0.2.0, left in 0.4.0 and came back.
KEPT = {
    "0.1.0": "Review the step.\n",
    "0.2.0": f"Review the step.\n{RULE}\n",
    "0.3.0": "Review the step.\nName a gap in the tests\n  late, and it does not block.\n",
    "0.4.0": "Review the step.\n",
    "0.10.0": f"Review the step.\n{RULE}\n",
}


class RunsHoldingTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.cache = self.tmp / "cache" / "hone"
        for version, text in KEPT.items():
            agents = self.cache / version / "agents"
            agents.mkdir(parents=True)
            (agents / "code-reviewer.md").write_text(text, encoding="utf-8")
        self.installed = self.cache / "0.10.0"
        for folder in ("bin", "hooks", "lib"):
            shutil.copytree(ROOT / folder, self.installed / folder, ignore=shutil.ignore_patterns("__pycache__"))
        (self.installed / ".claude-plugin").mkdir()
        (self.installed / ".claude-plugin" / "plugin.json").write_text('{"version": "0.10.0"}', encoding="utf-8")
        (self.cache / "notes").mkdir()  # not a version
        self.archive = self.tmp / self.hone_installed("archive-path").stdout.strip()

    def hone_installed(self, *args, stdin=None):
        """The hone command of the installed copy, as Claude Code runs it."""
        command = [shutil.which("sh") or "sh", (self.installed / "bin" / "hone").as_posix(), *args]
        return subprocess.run(command, cwd=self.repo, input=stdin, capture_output=True, encoding="utf-8", check=False)

    def add_run(self, plugin_version):
        run = self.archive / "runs" / f"run-{len(list((self.archive / 'runs').glob('*'))):02}"
        run.mkdir(parents=True)
        record = {"branch": "main", "status": "done", "plugin_version": plugin_version}
        (run / "run.json").write_text(json.dumps(record), encoding="utf-8")

    def versions_listed(self, text=RULE):
        """The plugin versions of the runs the command lists, and its first line."""
        result = self.hone_installed("runs", "--holding", "agents/code-reviewer.md", stdin=text)
        self.assertEqual(result.returncode, 0, result.stderr)
        first, *runs = result.stdout.splitlines()
        return first, [line.split("  plugin ")[1].split("  prompts ")[0] for line in runs]

    def test_lists_the_runs_on_every_version_that_has_the_rule(self):
        for version in ("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.10.0"):
            self.add_run(version)
        first, versions = self.versions_listed()
        self.assertEqual(versions, ["0.2.0", "0.3.0", "0.10.0"])
        self.assertEqual(
            first, "agents/code-reviewer.md has the text in hone 0.2.0, 0.3.0, 0.10.0, of the 5 versions kept here."
        )

    def test_a_run_over_an_update_needs_the_rule_in_each_of_its_versions(self):
        for version in ("0.1.0, 0.2.0", "0.2.0, 0.3.0", "unknown, 0.3.0"):
            self.add_run(version)
        self.assertEqual(self.versions_listed()[1], ["0.2.0, 0.3.0"])

    def test_a_version_that_is_not_kept_goes_by_the_kept_ones_around_it(self):
        for version in ("0.0.9", "0.1.5", "0.2.5", "0.3.5", "0.11.0"):
            self.add_run(version)
        self.assertEqual(self.versions_listed()[1], ["0.2.5", "0.11.0"])

    def test_uncommitted_changes_in_the_plugin_prove_nothing(self):
        for version in ("0.2.0+abc1234", "0.2.0+abc1234-dirty"):
            self.add_run(version)
        self.assertEqual(self.versions_listed()[1], ["0.2.0+abc1234"])

    def test_line_breaks_and_capitals_of_the_given_text_do_not_matter(self):
        self.add_run("0.3.0")
        self.assertEqual(self.versions_listed("name a gap in\nthe tests late,")[1], ["0.3.0"])

    def test_refuses_a_text_the_installed_version_does_not_have(self):
        for text, message in (("Another rule.", "does not have this text"), ("\n", "reads the text of the rule")):
            with self.subTest(text):
                result = self.hone_installed("runs", "--holding", "agents/code-reviewer.md", stdin=text)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_a_checkout_has_only_its_own_version(self):
        checkout = self.tmp / "0.0.1" / "hone"
        shutil.copytree(self.installed, checkout)
        git("init", "-q", cwd=checkout)
        self.installed = checkout
        for version in ("0.3.0", "0.10.0"):
            self.add_run(version)
        first, versions = self.versions_listed()
        self.assertEqual(versions, ["0.10.0"])
        self.assertIn("in hone 0.10.0, of the 1 versions kept here", first)
