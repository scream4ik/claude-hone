"""The hone command end to end, run through sh and bin/hone as Claude Code runs it."""

import json
import os
import stat
import subprocess
import urllib.parse

from hone import archive, errlog
from support import ROOT, TempHomeCase, git, needs_orphan_worktrees, posix_only


class ConfigCommandTest(TempHomeCase):
    def test_defaults_say_what_init_adds(self):
        repo = self.make_repo("shop")
        result = self.hone("config", cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"name": "shop"', result.stdout)
        self.assertIn("No .claude/hone.json: these are the defaults", result.stdout)
        self.assertIn("/hone:init", result.stdout)

    def test_an_invalid_configuration_stops_with_its_problems(self):
        repo = self.make_repo()
        (repo / ".claude").mkdir()
        (repo / ".claude" / "hone.json").write_text('{"packages": [], "storage": "cloud"}', encoding="utf-8")
        result = self.hone("config", cwd=repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("packages must be a non-empty list", result.stderr)


class IssueUrlTest(TempHomeCase):
    def test_links_a_ready_issue_in_the_hone_repository(self):
        issue = "# The reviewer misses X\n\n**Problem:** a — b `c`\n**Change:** agents/x.md\n"
        result = self.hone("issue-url", cwd=self.tmp, stdin=issue)
        self.assertEqual(result.returncode, 0, result.stderr)
        url = urllib.parse.urlsplit(result.stdout.strip())
        self.assertEqual(
            f"{url.scheme}://{url.netloc}{url.path}", "https://github.com/scream4ik/claude-hone/issues/new"
        )
        query = urllib.parse.parse_qs(url.query)
        self.assertEqual(query["template"], ["retro-proposal.md"])
        self.assertEqual(query["title"], ["The reviewer misses X"])
        self.assertRegex(query["body"][0], r"^\*\*Problem:\*\* a — b `c`\n\*\*Change:\*\* agents/x\.md\n\nhone \d+\.")
        template = ROOT / ".github" / "ISSUE_TEMPLATE" / query["template"][0]
        self.assertIn("labels: prompt", template.read_text(encoding="utf-8"))

    def test_refuses_text_without_a_title_or_too_long_for_a_link(self):
        result = self.hone("issue-url", cwd=self.tmp, stdin="**Problem:** x\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('a first line "# <title>"', result.stderr)
        result = self.hone("issue-url", cwd=self.tmp, stdin="# t\n" + "x " * 5000)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("more than GitHub takes", result.stderr)


class ArchiveCommandsTest(TempHomeCase):
    @posix_only
    def test_a_reader_that_stops_early_gets_no_traceback(self):
        repo = self.make_repo()
        plans = self.write_run(repo, events=[])
        with open(plans / "progress.md", "a", encoding="utf-8") as progress:
            progress.write("| S1 | done | 0 |\n" * 20000)  # far more than a pipe holds
        self.assertEqual(self.hone("finish", "--status", "done", cwd=repo).returncode, 0)
        run_id = self.hone("runs", cwd=repo).stdout.split()[0]
        pipe = f"sh {(ROOT / 'bin' / 'hone').as_posix()} show {run_id} progress.md | head -n 1"
        cut = subprocess.run(["sh", "-c", pipe], cwd=repo, capture_output=True, encoding="utf-8", check=False)
        self.assertEqual((cut.stdout, cut.stderr), ("| Step | Status | Fix rounds |\n", ""))

    def test_finish_prints_the_found_items_only_of_a_run_that_closed_them_itself(self):
        found = (
            "\n## Found\n\n| ID | Package | Found in | File | Problem | Status |\n|---|---|---|---|---|---|\n"
            "| F-1 | app | S1 | a.py | Defect: a lost error | left: the caller logs it |\n"
        )
        printed = (
            "Problems found outside the task, all closed:\n- left: F-1, a.py: a lost error Left because: the caller"
        )
        for found_items, status, table, expected in (
            ("fix", "done", found, True),
            ("fix", "done", "", False),
            ("fix", "abandoned", found, False),
            ("ask", "done", found, False),
        ):
            with self.subTest(found_items=found_items, status=status, table=bool(table)):
                repo = self.make_repo(f"{found_items}-{status}-{bool(table)}")
                (repo / ".claude").mkdir()
                hone_json = {"packages": [{"name": "app", "path": "."}], "found_items": found_items}
                (repo / ".claude" / "hone.json").write_text(json.dumps(hone_json), encoding="utf-8")
                with open(self.write_run(repo) / "progress.md", "a", encoding="utf-8") as file:
                    file.write(table)
                result = self.hone("finish", "--status", status, cwd=repo)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(printed in result.stdout, expected, result.stdout)
                self.assertEqual("outside the task" in result.stdout, expected)
                self.assertFalse(result.stdout.endswith("\n\n"))

    def test_a_run_with_a_step_that_waits_for_work_is_not_done(self):
        repo = self.make_repo()
        plans = self.write_run(repo)
        table = "| Step | Status | Fix rounds |\n|---|---|---|\n| S1 | done | 0 |\n| S2 | {} | 0 |\n| S3 | {} | 0 |\n"
        for second, third, named in (
            ("review", "done", "S2 is `review` in"),
            ("**coding**", "blocked: the user", "S2 is `coding`, S3 is `blocked` in"),
            ("", "left: not worth it", "S2 is without a status in"),
        ):
            with self.subTest(second=second):
                (plans / "progress.md").write_text(table.format(second, third), encoding="utf-8")
                result = self.hone("finish", "--status", "done", cwd=repo)
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"Not archived: {named} plans/progress.md.", result.stderr)
                self.assertFalse((plans / ".archived").exists())
        self.assertEqual(self.hone("finish", "--status", "abandoned", cwd=repo).returncode, 0)
        (plans / "progress.md").write_text(table.format("done", "`left`: not worth it"), encoding="utf-8")
        result = self.hone("finish", "--status", "done", "--force", cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_run_with_an_open_gap_in_its_tests_is_not_done(self):
        table = "\n## Cleanup\n\n| ID | Package | Found in | File | Change | Status |\n|---|---|---|---|---|---|\n"
        for change, status, as_status, archived in (
            ("Tests: the order of the notes", "open", "done", False),
            ("Tests: the order of the notes", "open", "abandoned", True),
            ("Tests: the order of the notes", "fixed", "done", True),
            ("Tests: the order of the notes", "left: not worth it", "done", True),
            ("a stale comment on the tests", "open", "done", True),
        ):
            with self.subTest(change=change, status=status, as_status=as_status):
                repo = self.make_repo(f"{change[:5].strip(': ')}-{status[:4]}-{as_status}")
                with open(self.write_run(repo) / "progress.md", "a", encoding="utf-8") as file:
                    file.write(f"{table}| CL-1 | app | S1 | a.py | {change} | {status} |\n")
                result = self.hone("finish", "--status", as_status, cwd=repo)
                self.assertEqual(result.returncode == 0, archived, result.stderr)
                self.assertEqual("CL-1" in result.stderr, not archived)
                self.assertEqual((repo / "plans" / ".archived").exists(), archived)

    def test_the_session_end_keeps_a_run_with_an_open_gap_in_its_tests(self):
        repo = self.make_repo()
        plans = self.write_run(repo)
        with open(plans / "progress.md", "a", encoding="utf-8") as file:
            file.write(
                "\n## Cleanup\n\n| ID | Package | Found in | File | Change | Status |\n|---|---|---|---|---|---|\n"
                "| CL-1 | app | S1 | a.py | Tests: the order | open |\n"
            )
        result = self.hone("auto", cwd=repo, stdin="{}", env={"CLAUDE_PROJECT_DIR": str(repo)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((plans / ".archived").exists())

    def test_finish_archives_once_and_summary_measures_it(self):
        repo = self.make_repo()
        additions = repo / ".claude" / "hone"
        additions.mkdir(parents=True)
        (additions / "architect.md").write_text("# Additions to /hone:architect\n\nOne more rule.\n", encoding="utf-8")
        review = {
            "kind": "review",
            "step": "S1",
            "agent_type": "hone:code-reviewer",
            "head": {"VERDICT": "APPROVED"},
            "report": "VERDICT: APPROVED\nBLOCKING: none\n",
            "usage": {"model": "claude-opus-5-5", "seconds": 60},
            "tools": {
                "calls": {"Bash": 4},
                "failed": {"exit code": 1},
                "polls": 0,
                "repeated": [{"command": "git diff", "times": 3}],
                "slow": [],
            },
        }
        plans = self.write_run(repo, events=[review])
        first = self.hone("finish", "--status", "done", cwd=repo)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("Archived as", first.stdout)
        later = "Extra steps run after this reach the archived run by themselves: their reports, plans/progress.md and"
        self.assertIn(later, first.stdout)
        self.assertIn("This run: 1 step, 0 fix rounds, 0 blocking review findings, 0 plan amendments.", first.stdout)
        self.assertIn("Sub-agents: 1 min, 0k output and 0k input tokens.", first.stdout)
        self.assertNotIn("/hone:retro", first.stdout)  # the Stop hook reminds of it
        self.assertFalse((plans / "events.jsonl").exists())
        self.assertTrue((plans / ".archived").exists())
        again = self.hone("finish", "--status", "done", cwd=repo).stdout
        self.assertIn("Already archived", again)
        self.assertIn(later, again)

        run_id = self.hone("runs", cwd=repo).stdout.split()[0]
        run = json.loads(self.hone("show", run_id, "run.json", cwd=repo).stdout)
        self.assertEqual((run["task_type"], run["status"]), ("feature", "done"))
        self.assertIn("plugin_version", run)
        summary = self.hone("summary", cwd=repo).stdout
        self.assertIn(f"| {run_id} | feature | done |", summary)
        self.assertIn("## By task type", summary)
        self.assertIn(f"| {run_id} | hone:code-reviewer | claude-opus-5-5 |", summary)
        self.assertIn("| plugin | agents/coder.md |", summary)
        # An event logged before the hook counted tool results has none to show.
        self.assertIn(f"| {run_id} | 1 | 4 | 1 | exit code 1 | 0 | 1 | 0 | 0 | not logged |", summary)
        self.assertIn("| hone:code-reviewer | 1 | 4.0 | 1 | exit code 1 | 0 | 1 | 0 | 0 | not logged |", summary)
        self.assertIn(f"- 3x by hone:code-reviewer in {run_id} S1: `git diff`", summary)
        self.assertIn(f"| {run_id} | not logged | | | | | | | |", summary)  # no sessions.json: no Sessions rows
        self.assertIn("| project | .claude/hone/architect.md | 7 |", summary)

    def test_a_run_names_every_plugin_version_that_ran_it(self):
        def event(**version):
            return {"kind": "implement", "step": "S1", "head": {"STATUS": "DONE"}, **version}

        cases = (
            ([event(plugin_version=v) for v in ("0.9.0", "0.9.0", "0.10.0", "0.9.0")], "0.9.0, 0.10.0"),
            ([event(), event(plugin_version="0.10.0")], "unknown, 0.10.0"),  # begun before events held the version
            ([event()], "unknown"),
            ([], archive.plugin_version()),
        )
        for number, (events, versions) in enumerate(cases):
            with self.subTest(versions):
                repo = self.make_repo(f"repo-{number}")
                self.write_run(repo, events=events)
                self.assertEqual(self.hone("finish", "--status", "done", cwd=repo).returncode, 0)
                self.assertIn(f"  plugin {versions}  prompts ", self.hone("runs", cwd=repo).stdout)
                self.assertIn(f" | done | {versions} | ", self.hone("summary", cwd=repo).stdout)

    def test_save_retro_needs_both_cover_lines_and_marks_runs_reviewed(self):
        repo = self.make_repo()
        self.write_run(repo)
        self.hone("finish", "--status", "done", cwd=repo)
        run_id = self.hone("pending", cwd=repo).stdout.strip()
        report = repo / "plans" / "retro.md"
        report.write_text(f"# Retro\n\nRuns covered: {run_id}\n", encoding="utf-8")
        refused = self.hone("save-retro", str(report), cwd=repo)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Audit covered", refused.stderr)
        report.write_text(
            f"# Retro\n\nRuns covered: {run_id}\nAudit covered: none\n\nR-1: a rule → the reviewer checks it.\n",
            encoding="utf-8",
        )
        notes = repo / "plans" / "retro-notes.md"
        notes.write_text("## the run\n- S1: a defect\n", encoding="utf-8")
        saved = self.hone("save-retro", str(report), "--date", "2026-12-01", cwd=repo)
        self.assertEqual(saved.returncode, 0, saved.stderr)
        self.assertFalse(report.exists())
        self.assertFalse(notes.exists())
        self.assertEqual(self.hone("pending", cwd=repo).stdout.strip(), "")
        latest = self.hone("retro", cwd=repo)
        self.assertEqual(latest.returncode, 0, latest.stderr)
        # "→" is not in the Windows code pages: printing it fails unless Python writes UTF-8.
        self.assertIn("Audit covered: none\n\nR-1: a rule → the reviewer checks it.", latest.stdout)

        out = self.tmp / "pages" / "retro.html"
        page = self.hone("retro-page", "--out", str(out), cwd=repo)
        self.assertEqual(page.returncode, 0, page.stderr)
        self.assertEqual(page.stdout.strip(), str(out.resolve()))
        self.assertIn("<title>shop retro 2026-12-01</title>", out.read_text(encoding="utf-8"))
        self.assertIn("R-1: a rule → the reviewer checks it.", out.read_text(encoding="utf-8"))
        self.assertIn("No retro for 2026-01-01.", self.hone("retro-page", "2026-01-01", cwd=repo).stderr)

    def test_session_end_archives_only_a_finished_run(self):
        repo = self.make_repo()
        plans = self.write_run(repo)
        (plans / "progress.md").write_text("| Step | Status |\n|---|---|\n| S1 | in progress |\n", encoding="utf-8")
        env = {"CLAUDE_PROJECT_DIR": str(repo)}
        self.assertEqual(self.hone("auto", cwd=repo, stdin="{}", env=env).returncode, 0)
        self.assertEqual(self.hone("runs", cwd=repo).stdout.strip(), "")
        # A step the user decided to leave needs no more work.
        done = "| Step | Status |\n|---|---|\n| S1 | done |\n| X1 | left: not worth it |\n"
        (plans / "progress.md").write_text(done, encoding="utf-8")
        self.assertEqual(self.hone("auto", cwd=repo, stdin="{}", env=env).returncode, 0)
        self.assertEqual(len(self.hone("runs", cwd=repo).stdout.splitlines()), 1)
        self.assertEqual(errlog.read(), [])

    def test_a_session_end_after_its_work_tree_was_removed_is_no_error(self):
        repo = self.make_repo()
        gone = self.tmp / "removed"
        stdin = json.dumps({"session_id": "s", "transcript_path": str(self.tmp / "t.jsonl"), "cwd": str(gone)})
        for env in ({"CLAUDE_PROJECT_DIR": str(gone)}, {"CLAUDE_PROJECT_DIR": ""}):
            result = self.hone("auto", cwd=repo, stdin=stdin, env=env)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual(errlog.read(), [])

    def test_a_session_end_that_fails_logs_why_for_the_doctor(self):
        repo = self.make_repo()
        self.write_run(repo)
        (repo / ".claude").mkdir()
        (repo / ".claude" / "hone.json").write_text('{"packages": [], "storage": "cloud"}', encoding="utf-8")
        result = self.hone("auto", cwd=repo, stdin="{}", env={"CLAUDE_PROJECT_DIR": str(repo)})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        [entry] = errlog.read()
        self.assertEqual((entry["source"], entry["project"]), ("hone auto", str(repo)))
        self.assertIn("packages must be a non-empty list", entry["error"])
        doctor = self.hone("doctor", cwd=repo).stdout
        self.assertIn("[WARN] hone auto: 1 error in the last 14 days", doctor)
        self.assertIn("hone pending", doctor)

    def test_audit_publish_says_what_it_did(self):
        repo = self.make_repo()
        audit_dir = self.hone("audit-dir", cwd=repo).stdout.strip()
        self.assertEqual(
            self.hone("audit-publish", "-m", "audit: empty", cwd=repo).stdout.strip(), "Nothing new to commit."
        )
        with open(os.path.join(audit_dir, "audit-2026-12-01.md"), "w", encoding="utf-8") as f:
            f.write("# Audit\n")
        self.assertEqual(self.hone("audit-publish", "-m", "audit: one", cwd=repo).stdout.strip(), "Committed.")


@needs_orphan_worktrees
class ImportStorageTest(TempHomeCase):
    def test_moves_local_runs_into_branch_storage(self):
        repo = self.make_repo()
        origin = self.make_origin(repo)
        self.write_run(repo)
        self.hone("finish", "--status", "done", cwd=repo)
        (repo / ".claude").mkdir()
        (repo / ".claude" / "hone.json").write_text(
            '{"packages": [{"name": "app", "path": "."}], "storage": "branch"}', encoding="utf-8"
        )
        same = self.hone("import-storage", "branch", cwd=repo)
        self.assertNotEqual(same.returncode, 0)
        self.assertIn("already uses branch storage", same.stderr)
        result = self.hone("import-storage", "local", cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("archive: imported, pushed.", result.stdout)
        self.assertEqual(len(self.hone("runs", cwd=repo).stdout.splitlines()), 1)
        self.assertIn("refs/heads/hone-archive", git("ls-remote", str(origin), cwd=repo))
        again = self.hone("import-storage", "local", cwd=repo).stdout
        self.assertIn("archive: nothing new to import", again)


@posix_only
class SandboxHintTest(TempHomeCase):
    def refused_finish(self, repo):
        """Run hone finish in REPO with the stores' folder locked, as the sandbox locks it."""
        if os.geteuid() == 0:
            self.skipTest("root ignores directory permissions")
        self.write_run(repo)
        locked = self.home / ".hone"
        locked.mkdir()
        os.chmod(locked, stat.S_IRUSR | stat.S_IXUSR)
        try:
            return self.hone("finish", "--status", "done", cwd=repo)
        finally:
            os.chmod(locked, stat.S_IRWXU)

    def test_a_refused_write_explains_the_sandbox_setting(self):
        result = self.refused_finish(self.make_repo())
        self.assertEqual(result.returncode, 1)
        self.assertIn('"excludedCommands": ["hone *"]', result.stderr)
        self.assertIn('a bare "hone" matches only `hone` alone', result.stderr)
        self.assertIn("  hone finish --status done\n", result.stderr)

    def test_with_the_setting_in_place_it_asks_for_a_command_of_its_own(self):
        repo = self.make_repo()
        (repo / ".claude").mkdir()
        (repo / ".claude" / "settings.json").write_text(
            json.dumps({"sandbox": {"enabled": True, "excludedCommands": ["hone *"]}}), encoding="utf-8"
        )
        result = self.refused_finish(repo)
        self.assertEqual(result.returncode, 1)
        self.assertIn('though "hone *" is in sandbox.excludedCommands', result.stderr)
        self.assertIn("Run hone again as a Bash command of its own", result.stderr)
        self.assertIn("`hone ...; echo $?`", result.stderr)
        self.assertIn("with the sandbox\nleft on", result.stderr)
        self.assertIn("  hone finish --status done\n", result.stderr)
        self.assertNotIn('add "hone', result.stderr)
