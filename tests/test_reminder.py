"""Once enough runs wait for a retro, hooks remind the user of it and of an audit: after a run and when a task starts."""

import json
import os

from hone import archive, errlog, storage
from support import TempHomeCase, run_hook


class RetroReminderTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.archive = storage.ensure("archive", "local", self.repo)

    def add_runs(self, count, start=0):
        names = [f"run-{number:02}" for number in range(start, start + count)]
        for name in names:
            (self.archive / "runs" / name).mkdir(parents=True)
            (self.archive / "runs" / name / "run.json").write_text(json.dumps({"run_id": name}), encoding="utf-8")
        return names

    def add_retro(self, runs, audit="none"):
        (self.archive / "retros").mkdir(exist_ok=True)
        text = f"# Retro\n\nRuns covered: {', '.join(runs)}\nAudit covered: {audit}\n"
        (self.archive / "retros" / "2026-12-10.md").write_text(text, encoding="utf-8")

    def add_audit(self, name):
        (storage.ensure("audit", "local", self.repo) / name).write_text("# Audit\n", encoding="utf-8")

    def reminder(self):
        return archive.retro_reminder(self.archive, self.repo)

    def test_nothing_before_the_tenth_run(self):
        self.add_runs(9)
        self.assertEqual(self.reminder(), "")

    def test_the_first_retro(self):
        self.add_runs(10)
        self.assertIn("10 runs and no retro yet. Run /hone:audit, then /hone:retro", self.reminder())

    def test_counts_only_the_runs_since_the_last_retro(self):
        self.add_retro(self.add_runs(12), audit="audit-2026-12-10.md, RF-020")
        self.add_audit("audit-2026-12-10.md")
        self.add_runs(9, start=12)
        self.assertEqual(self.reminder(), "")
        self.add_runs(2, start=21)
        self.assertIn("Time for a retro: 11 runs since the last one. Run /hone:audit, then", self.reminder())

    def test_an_audit_that_no_retro_has_read_is_not_asked_for_again(self):
        self.add_retro(self.add_runs(3), audit="audit-2026-12-10.md, RF-020")
        self.add_audit("audit-2026-12-10.md")
        self.add_audit("audit-2026-12-24.md")
        self.add_runs(10, start=3)
        self.assertIn("Run /hone:retro in a new session: it turns these runs and audit-2026-12-24.md", self.reminder())
        self.assertNotIn("/hone:audit", self.reminder())

    def stop(self, skill="development"):
        """What the Stop hook of a session running SKILL shows the user."""
        transcript = self.tmp / f"{skill}.jsonl"
        command = {"type": "user", "message": {"content": f"<command-name>/hone:{skill}</command-name>"}}
        transcript.write_text(json.dumps(command) + "\n", encoding="utf-8")
        payload = {"session_id": skill, "transcript_path": str(transcript), "hook_event_name": "Stop"}
        result = run_hook("log_session.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual((result.returncode, result.stderr, errlog.read()), (0, "", []))
        return json.loads(result.stdout)["systemMessage"] if result.stdout else ""

    def test_the_stop_hook_shows_it_once_after_each_run(self):
        self.add_runs(9)
        plans = self.write_run(self.repo)
        self.assertEqual(self.stop(), "")  # the run is not archived yet
        self.assertEqual(self.hone("finish", "--status", "done", cwd=self.repo).returncode, 0)
        archived_at = (plans / ".archived").stat().st_mtime_ns
        self.assertIn("hone: 10 runs and no retro yet.", self.stop())
        self.assertEqual((plans / ".archived").stat().st_mtime_ns, archived_at)
        self.assertEqual(self.stop(), "")
        self.write_run(self.repo, title="the next run")
        self.assertEqual(self.hone("finish", "--status", "done", cwd=self.repo).returncode, 0)
        self.assertIn("11 runs and no retro yet.", self.stop())

    def test_the_stop_hook_is_silent_in_the_audit_and_retro_sessions(self):
        self.add_runs(9)
        self.write_run(self.repo)
        self.assertEqual(self.hone("finish", "--status", "done", cwd=self.repo).returncode, 0)
        self.assertEqual((self.stop("audit"), self.stop("retro")), ("", ""))
        self.assertIn("10 runs and no retro yet.", self.stop("requirements"))

    def start(self, prompt):
        """What the user sees when they send PROMPT."""
        payload = {"session_id": "s", "hook_event_name": "UserPromptSubmit", "prompt": prompt, "cwd": str(self.repo)}
        result = run_hook("remind_retro.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual((result.returncode, result.stderr, errlog.read()), (0, "", []))
        return json.loads(result.stdout)["systemMessage"] if result.stdout else ""

    def test_the_start_of_a_task_shows_it(self):
        self.add_runs(9)
        self.assertEqual(self.start("/hone:requirements a page"), "")
        self.add_runs(1, start=9)
        for prompt in (
            "/hone:requirements a page",
            "/hone:requirements",
            "/hone:architect fix the sum\nand more",
            "/hone:architect\nfix the sum",
        ):
            self.assertIn("hone: 10 runs and no retro yet. Run /hone:audit", self.start(prompt), prompt)

    def test_other_prompts_show_nothing(self):
        self.add_runs(10)
        for prompt in ("/hone:architect", "/hone:architect \n", "/hone:development", "/hone:retro", "add a page",
                       "what does /hone:requirements do?", ""):  # fmt: skip
            self.assertEqual(self.start(prompt), "", prompt)

    def test_the_start_of_a_task_creates_no_archive(self):
        other = self.make_repo("other")
        self.repo = other
        self.assertEqual(self.start("/hone:requirements a page"), "")
        self.assertIsNone(storage.existing("archive", "local", other))

    def test_the_stop_hook_is_silent_while_few_runs_wait(self):
        self.write_run(self.repo)
        self.assertEqual(self.hone("finish", "--status", "done", cwd=self.repo).returncode, 0)
        self.assertEqual(self.stop(), "")
