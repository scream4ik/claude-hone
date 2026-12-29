"""`hone doctor`, and the commands that carry out its fixes for the stores: `hone publish` and
`hone import-storage FOLDER`."""

import json
import shutil
from datetime import datetime, timedelta, timezone

from hone import doctor, storage
from support import TempHomeCase, git, needs_orphan_worktrees, remove_tree

ALLOW_HONE = {"permissions": {"allow": ["Bash(hone *)"]}}


class DoctorTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()

    def settings(self, data, name="settings.json"):
        (self.repo / ".claude").mkdir(exist_ok=True)
        (self.repo / ".claude" / name).write_text(json.dumps(data), encoding="utf-8")

    def doctor(self, cwd=None):
        return self.hone("doctor", cwd=cwd or self.repo)

    def test_a_fresh_repository_needs_the_permission_and_plans_ignored(self):
        result = self.doctor()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no .claude/hone.json: the whole repository is one package", result.stdout)
        self.assertIn("[  OK] Python", result.stdout)
        self.assertIn("[WARN] no permission rule allows the hone command", result.stdout)
        self.assertIn('fix: add "Bash(hone *)" to permissions.allow', result.stdout)
        self.assertIn("[WARN] git does not ignore plans/", result.stdout)
        self.assertIn("fix: the next `hone start` adds it to .git/info/exclude", result.stdout)
        self.assertIn("0 problems, 2 warnings.", result.stdout)
        self.settings(ALLOW_HONE)
        (self.repo / ".gitignore").write_text("plans/\n", encoding="utf-8")
        out = self.doctor().stdout
        self.assertIn("[  OK] git ignores plans/", out)
        self.assertIn("Everything hone needs is in place.", out)

    def test_plan_files_in_git_are_named_with_how_to_untrack_them(self):
        self.write_run(self.repo)
        git("add", "plans", cwd=self.repo)
        git("commit", "-q", "-m", "plans", cwd=self.repo)
        out = self.doctor().stdout
        self.assertIn("[WARN] git tracks 3 files in plans/ (plans/events.jsonl, plans/implementation-plan.md", out)
        self.assertIn('fix: add "plans/" to .gitignore, then `git rm -r --cached plans` and commit', out)
        (self.repo / ".gitignore").write_text("plans/\n", encoding="utf-8")
        self.assertIn("fix: `git rm -r --cached plans` and commit", self.doctor().stdout)
        git("rm", "-r", "-q", "--cached", "plans", cwd=self.repo)
        self.assertIn("[  OK] git ignores plans/", self.doctor().stdout)

    def test_the_reply_fields_come_from_the_briefs(self):
        self.assertEqual(
            doctor.reply_fields("VERDICT", "review-reply.md"),
            ["BLOCKING", "CLEANUP", "FOUND", "NON_BLOCKING", "PLAN_PROBLEM", "CHECKED"],
        )
        self.assertEqual(doctor.reply_fields("STATUS", "coder-reply.md")[:2], ["FILES CHANGED", "EXTRA FILES"])

    def test_an_agent_with_an_older_copy_of_the_reply_fields_is_named(self):
        (self.repo / ".claude" / "agents").mkdir(parents=True)
        (self.repo / ".claude" / "hone.json").write_text(
            json.dumps({"packages": [{"name": "core", "path": ".", "reviewer": "core-reviewer"}]}), encoding="utf-8"
        )
        agent = self.repo / ".claude" / "agents" / "core-reviewer.md"
        agent.write_text(
            "- **BLOCKING:** wrong.\n- **CLEANUP:** stale text.\n- **NON_BLOCKING:** a suggestion.\n"
            "- **PLAN_PROBLEM:** the plan is wrong.\n",
            encoding="utf-8",
        )
        out = self.doctor().stdout
        self.assertIn(
            "[WARN] agent core-reviewer holds a copy of the reviewer's reply fields from an older hone: it lacks "
            "FOUND, CHECKED",
            out,
        )
        self.assertIn("fix: update the copy from PIPELINE REVIEWS in hone's agents/code-reviewer.md", out)
        agent.write_text("Reply in the format of the orchestrator's message.\n", encoding="utf-8")
        self.assertNotIn("core-reviewer holds a copy", self.doctor().stdout)

    def test_the_agent_of_a_gate_is_checked_too(self):
        (self.repo / ".claude" / "agents").mkdir(parents=True)
        gates = [{"status": "qa", "agent": "core-qa"}]
        (self.repo / ".claude" / "hone.json").write_text(
            json.dumps({"packages": [{"name": "core", "path": ".", "gates": gates}]}), encoding="utf-8"
        )
        self.assertIn("agent core-qa, named in .claude/hone.json, is missing", self.doctor().stdout)
        agent = self.repo / ".claude" / "agents" / "core-qa.md"
        agent.write_text("- **BLOCKING:** wrong.\n- **CLEANUP:** stale text.\n", encoding="utf-8")
        self.assertIn("agent core-qa holds a copy of the gate's reply fields", self.doctor().stdout)

    def test_a_bare_sandbox_exclusion_fails_and_both_wildcard_forms_pass(self):
        self.settings({**ALLOW_HONE, "sandbox": {"enabled": True, "excludedCommands": ["hone"]}})
        result = self.doctor()
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "[FAIL] sandbox.excludedCommands has 'hone', which matches only `hone` with no arguments", result.stdout
        )
        self.assertIn('fix: add "hone *" to sandbox.excludedCommands', result.stdout)
        for form in ("hone *", "hone:*"):
            self.settings({"sandbox": {"enabled": True, "excludedCommands": [form]}}, name="settings.local.json")
            result = self.doctor()
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn(f"[  OK] the sandbox lets hone run outside it ({form})", result.stdout)

    def test_space_star_rules_cover_rtk_hone(self):
        (self.repo / "CLAUDE.md").write_text("Prefix every shell command with `rtk`.\n", encoding="utf-8")
        self.settings(
            {
                "permissions": {"allow": ["Bash(hone *)", "Bash(rtk hone *)"]},
                "sandbox": {"enabled": True, "excludedCommands": ["hone *", "rtk hone *"]},
            }
        )
        result = self.doctor()
        self.assertNotIn("rtk hone", result.stdout)
        self.assertIn("[  OK] the sandbox lets hone run outside it (hone *)", result.stdout)

    def test_names_settings_that_break_or_double_what_hone_does(self):
        (self.repo / "CLAUDE.md").write_text("Prefix every shell command with `rtk`.\n", encoding="utf-8")
        hook = {"hooks": [{"type": "command", "command": "python3 .claude/hooks/log_subagent.py"}]}
        self.settings({**ALLOW_HONE, "hooks": {"SubagentStop": [hook]}})
        (self.repo / ".claude" / "settings.local.json").write_text("{not json", encoding="utf-8")
        out = self.doctor().stdout
        self.assertIn("settings.local.json is not valid JSON", out)
        self.assertIn("agents may type `rtk hone …`", out)
        self.assertIn("each report is logged twice", out)

    def test_agents_and_skills_the_configuration_names_must_exist(self):
        package = {"name": "app", "path": ".", "skill": "app-rules", "coder": "coder-app"}
        self.settings(ALLOW_HONE)
        (self.repo / ".claude" / "hone.json").write_text(json.dumps({"packages": [package]}), encoding="utf-8")
        result = self.doctor()
        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAIL] agent coder-app, named in .claude/hone.json, is missing", result.stdout)
        self.assertIn("[FAIL] skill app-rules, named in .claude/hone.json, is missing", result.stdout)
        (self.home / ".claude" / "skills" / "app-rules").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "app-rules" / "SKILL.md").write_text("# rules\n", encoding="utf-8")
        self.assertIn("[WARN] skill app-rules is only in your own ~/.claude/skills", self.doctor().stdout)

    def test_a_finished_run_must_be_archived(self):
        self.write_run(self.repo)
        out = self.doctor().stdout
        self.assertIn("[WARN] the run in plans/ is finished but not archived", out)
        self.assertIn("fix: hone finish --status done", out)
        self.hone("finish", "--status", "done", cwd=self.repo)
        self.assertIn("[  OK] the run in plans/ is archived; `hone start` clears it", self.doctor().stdout)

    def test_runs_whose_reports_were_lost_or_logged_twice(self):
        report = {"agent_id": "a1", "kind": "review", "step": "S1", "head": {"VERDICT": "APPROVED"}, "report": "ok"}
        self.write_run(self.repo, title="doubled", events=[report, report])
        self.hone("finish", "--status", "done", cwd=self.repo)
        self.write_run(self.repo, title="silent")
        self.hone("finish", "--status", "done", cwd=self.repo)
        self.write_run(self.repo, title="dropped")
        self.hone("finish", "--status", "abandoned", cwd=self.repo)
        runs = self.hone("runs", cwd=self.repo).stdout.splitlines()
        doubled, silent, dropped = (
            next(line.split()[0] for line in runs if name in line) for name in ("doubled", "silent", "dropped")
        )
        out = self.doctor().stdout
        self.assertIn(f"[WARN] runs with reports logged twice: {doubled}", out)
        self.assertIn(f"[WARN] runs archived without a single sub-agent report: {silent}\n", out)
        self.assertNotIn(dropped, out)

    def test_reports_the_recent_errors_of_this_project_only(self):
        now = datetime.now(timezone.utc)
        nested = self.repo / "vendor" / "lib"
        nested.mkdir(parents=True)
        git("init", "-q", cwd=nested)
        entries = [
            {
                "ts": now.isoformat(),
                "source": "hook log_subagent",
                "project": str(self.repo / "packages" / "api"),
                "error": "KeyError: 'usage'",
                "where": "log_subagent.py:83",
            },
            {
                "ts": now.isoformat(),
                "source": "hook guard_archive",
                "project": str(self.tmp / "elsewhere"),
                "error": "ValueError: not ours",
                "where": "guard_archive.py:32",
            },
            {
                "ts": now.isoformat(),
                "source": "hook guard_archive",
                "project": str(nested / "src"),
                "error": "ValueError: nested",
                "where": "guard_archive.py:32",
            },
            {
                "ts": (now - timedelta(days=30)).isoformat(),
                "source": "hone auto",
                "project": str(self.repo),
                "error": "OSError: long ago",
                "where": "archive.py:384",
            },
        ]
        log = self.home / ".hone" / "errors.log"
        log.parent.mkdir()
        log.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
        out = self.doctor().stdout
        self.assertIn("[WARN] hook log_subagent: 1 error in the last 14 days", out)
        self.assertIn("KeyError: 'usage' (log_subagent.py:83)", out)
        self.assertIn("fix: reports of those sub-agents are missing from their runs", out)
        self.assertNotIn("not ours", out)
        self.assertNotIn("nested", out)
        self.assertNotIn("long ago", out)
        self.assertIn("ValueError: nested", self.doctor(cwd=nested).stdout)

    def test_a_command_error_belongs_to_the_repository_it_ran_in(self):
        other = self.make_repo("other")
        self.write_run(other)
        self.hone("finish", "--status", "done", cwd=other)
        [run_id] = self.hone("runs", cwd=other).stdout.split()[:1]
        run_json = storage.local_root(other) / storage.KINDS["archive"] / "runs" / run_id / "run.json"
        run_json.write_text("{broken", encoding="utf-8")
        failed = self.hone("runs", cwd=other, env={"CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("[WARN] hone runs: 1 error", self.doctor(cwd=other).stdout)
        self.assertNotIn("hone runs", self.doctor().stdout)

    def test_finds_the_store_of_a_project_that_moved(self):
        (self.tmp / "old").mkdir()
        (self.tmp / "new").mkdir()
        old = self.make_repo("old/shop")
        self.make_repo("new/shop")  # another live repository of the same name: not a moved one
        self.hone("audit-dir", cwd=self.tmp / "new" / "shop")
        self.write_run(old)
        self.hone("finish", "--status", "done", cwd=old)
        old_store = storage.local_root(old)
        moved = self.tmp / "moved" / "shop"
        moved.parent.mkdir()
        shutil.move(str(old), str(moved))
        self.assertEqual(self.hone("runs", cwd=moved).stdout, "")

        out = self.doctor(cwd=moved).stdout
        self.assertIn(f"[WARN] {old_store} holds the runs and audits of a repository named shop at {old}", out)
        self.assertIn(f"fix: `hone import-storage {old_store}` copies them into this project's store", out)
        self.assertEqual(out.count("holds the runs and audits"), 1)
        imported = self.hone("import-storage", str(old_store), cwd=moved)
        self.assertEqual(imported.returncode, 0, imported.stderr)
        self.assertEqual(imported.stdout.splitlines()[0], "archive: imported.")
        self.assertEqual(len(self.hone("runs", cwd=moved).stdout.splitlines()), 1)
        own = self.hone("import-storage", str(storage.local_root(moved)), cwd=moved)
        self.assertIn("is this project's own store", own.stderr)
        remove_tree(old_store)
        self.assertNotIn("holds the runs and audits", self.doctor(cwd=moved).stdout)

    def test_outside_a_repository_it_says_so(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        result = self.doctor(cwd=outside)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[FAIL] not inside a git repository", result.stdout)


@needs_orphan_worktrees
class BranchStoresTest(TempHomeCase):
    def test_publish_pushes_what_a_session_end_left_behind(self):
        repo = self.make_repo()
        origin = self.make_origin(repo)
        (repo / ".claude").mkdir()
        (repo / ".claude" / "hone.json").write_text(
            '{"packages": [{"name": "app", "path": "."}], "storage": "branch"}', encoding="utf-8"
        )
        self.write_run(repo)
        self.hone("auto", cwd=repo, stdin="{}", env={"CLAUDE_PROJECT_DIR": str(repo)})
        self.assertNotIn("hone-archive", git("ls-remote", str(origin), cwd=repo))
        out = self.hone("doctor", cwd=repo).stdout
        self.assertIn("[WARN] archive branch hone-archive is not on origin", out)
        self.assertIn("fix: `hone publish` pushes it", out)

        result = self.hone("publish", cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.splitlines(), ["archive: nothing new to commit, pushed.", "audit: no store yet."]
        )
        self.assertIn("refs/heads/hone-archive", git("ls-remote", str(origin), cwd=repo))
        self.assertNotIn("hone-archive is not on origin", self.hone("doctor", cwd=repo).stdout)

        self.write_run(repo, title="second")
        self.hone("auto", cwd=repo, stdin="{}", env={"CLAUDE_PROJECT_DIR": str(repo)})
        out = self.hone("doctor", cwd=repo).stdout
        self.assertIn("[WARN] archive branch hone-archive: 1 commit not pushed", out)
        self.assertIn("fix: `hone publish` pushes it\n", out)
        published = self.hone("publish", cwd=repo).stdout.splitlines()
        self.assertEqual(published[0], "archive: nothing new to commit, pushed.")
        self.assertNotIn("not pushed", self.hone("doctor", cwd=repo).stdout)

    def test_a_project_that_moved_has_its_checkouts_repaired(self):
        (self.tmp / "old").mkdir()
        old = self.make_repo("old/shop")
        self.make_origin(old)
        (old / ".claude").mkdir()
        (old / ".claude" / "hone.json").write_text(
            '{"packages": [{"name": "app", "path": "."}], "storage": "branch"}', encoding="utf-8"
        )
        self.write_run(old)
        self.hone("finish", "--status", "done", cwd=old)
        moved = self.tmp / "shop"
        shutil.move(str(old), str(moved))

        result = self.hone("doctor", cwd=moved)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"[FAIL] archive worktree {self.home / 'shop-hone-archive'} has lost its link", result.stdout)
        self.assertIn("fix: run `git worktree repair` in the project", result.stdout)
        git("worktree", "repair", cwd=moved)
        result = self.hone("doctor", cwd=moved)
        self.assertNotIn("lost its link", result.stdout)
        self.assertEqual(len(self.hone("runs", cwd=moved).stdout.splitlines()), 1)
