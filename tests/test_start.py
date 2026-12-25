"""`hone start`: a new task begins with a plans/ that holds no earlier run, and never over an unfinished one."""

import os

from hone import errlog
from support import TempHomeCase, git

PLAN_B = "# Implementation Plan: rate limits\n\n| Step | Agent / skill |\n|---|---|\n| S1 | `hone:coder` |\n"


class StartTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.plans = self.repo / "plans"

    def start(self):
        return self.hone("start", cwd=self.repo)

    def later_than_the_archive(self, name):
        """Stamp plans/NAME a few seconds after the archive marker, as a file written for the next task would be."""
        marker = (self.plans / ".archived").stat().st_mtime
        os.utime(self.plans / name, (marker + 5, marker + 5))

    def test_an_empty_plans_folder_is_ready(self):
        result = self.start()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "plans/ holds no run: ready for a new task.")

    def test_git_ignores_plans_with_nothing_to_commit(self):
        exclude = self.repo / ".git" / "info" / "exclude"
        exclude.write_text("*.log", encoding="utf-8")  # a line without its newline
        first = self.start()
        self.assertIn("Added plans/ to .git/info/exclude", first.stdout)
        self.assertEqual(exclude.read_text(encoding="utf-8"), "*.log\nplans/\n")
        self.plans.mkdir()
        (self.plans / "requirements.md").write_text("# R\n", encoding="utf-8")
        self.assertEqual(git("status", "--porcelain", cwd=self.repo), "")
        again = self.start()
        self.assertNotIn("Added plans/", again.stdout)
        self.assertEqual(exclude.read_text(encoding="utf-8"), "*.log\nplans/\n")

    def test_a_gitignore_that_ignores_plans_is_left_alone(self):
        (self.repo / ".gitignore").write_text("plans/\n", encoding="utf-8")
        exclude = self.repo / ".git" / "info" / "exclude"
        before = exclude.read_text(encoding="utf-8") if exclude.exists() else None
        self.assertNotIn("Added plans/", self.start().stdout)
        self.assertEqual(exclude.read_text(encoding="utf-8") if exclude.exists() else None, before)

    def test_a_plan_that_has_not_run_stays(self):
        self.plans.mkdir()
        (self.plans / "implementation-plan.md").write_text(PLAN_B, encoding="utf-8")
        result = self.start()
        self.assertEqual(result.returncode, 0)
        self.assertIn("a plan that has not run yet", result.stdout)
        self.assertTrue((self.plans / "implementation-plan.md").exists())

    def test_an_unfinished_run_stops_it_and_changes_nothing(self):
        self.write_run(self.repo)
        progress = "| Step | Status |\n|---|---|\n| S1 | done |\n| S2 | coding |\n"
        (self.plans / "progress.md").write_text(progress, encoding="utf-8")
        before = sorted(p.name for p in self.plans.iterdir())
        result = self.start()
        self.assertEqual(result.returncode, 1)
        self.assertIn("plans/ holds an unfinished run: 1 of 2 steps done", result.stderr)
        self.assertIn("hone finish --status abandoned", result.stderr)
        self.assertEqual(sorted(p.name for p in self.plans.iterdir()), before)
        self.assertEqual(errlog.read(), [])

    def test_an_archived_run_is_cleared_but_the_next_tasks_files_stay(self):
        self.write_run(self.repo)
        (self.plans / "requirements.md").write_text("# Requirements: notes\n", encoding="utf-8")
        (self.plans / "notes.md").write_text("my own notes\n", encoding="utf-8")
        self.hone("finish", "--status", "done", cwd=self.repo)
        result = self.start()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Cleared the archived run", result.stdout)
        self.assertEqual(sorted(p.name for p in self.plans.iterdir()), ["notes.md"])
        self.assertEqual(len(self.hone("runs", cwd=self.repo).stdout.splitlines()), 1)

        self.write_run(self.repo, title="second")
        self.hone("finish", "--status", "done", cwd=self.repo)
        (self.plans / "requirements.md").write_text("# Requirements: the next task\n", encoding="utf-8")
        self.later_than_the_archive("requirements.md")
        result = self.start()
        self.assertIn("Kept plans/requirements.md", result.stdout)
        self.assertEqual(sorted(p.name for p in self.plans.iterdir()), ["notes.md", "requirements.md"])

    def test_the_architects_notes_go_with_their_run(self):
        self.write_run(self.repo)
        (self.plans / "architect-notes.md").write_text("- api/routes.py: the handlers\n", encoding="utf-8")
        self.hone("finish", "--status", "done", cwd=self.repo)
        run = self.hone("runs", cwd=self.repo).stdout.split()[0]
        shown = self.hone("show", run, "architect-notes.md", cwd=self.repo)
        self.assertEqual(shown.stdout, "- api/routes.py: the handlers\n")
        self.start()
        self.assertFalse((self.plans / "architect-notes.md").exists())

    def test_the_overview_goes_with_its_run(self):
        self.write_run(self.repo)
        overview = "# Notes: what this run will do\n\n## What changed against the plan\nNothing.\n"
        (self.plans / "overview.md").write_text(overview, encoding="utf-8")
        self.hone("finish", "--status", "done", cwd=self.repo)
        run = self.hone("runs", cwd=self.repo).stdout.split()[0]
        shown = self.hone("show", run, "overview.md", cwd=self.repo)
        self.assertEqual(shown.stdout, overview)
        self.start()
        self.assertFalse((self.plans / "overview.md").exists())

    def test_the_next_tasks_notes_stay(self):
        self.write_run(self.repo)
        self.hone("finish", "--status", "done", cwd=self.repo)
        (self.plans / "architect-notes.md").write_text("- the next task\n", encoding="utf-8")
        self.later_than_the_archive("architect-notes.md")
        result = self.start()
        self.assertIn("Kept plans/architect-notes.md", result.stdout)
        self.assertTrue((self.plans / "architect-notes.md").exists())

    def test_a_finished_run_is_archived_first(self):
        self.write_run(self.repo)
        result = self.start()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("was not archived yet: archived as", result.stdout)
        self.assertEqual(len(self.hone("runs", cwd=self.repo).stdout.splitlines()), 1)
        self.assertFalse((self.plans / "implementation-plan.md").exists())

    def test_a_new_plan_never_inherits_the_progress_of_an_archived_run(self):
        self.write_run(self.repo)
        self.hone("finish", "--status", "done", cwd=self.repo)
        # A new plan written over the archived one without `hone start`: the progress beside it is the old run's.
        (self.plans / "implementation-plan.md").write_text(PLAN_B, encoding="utf-8")
        env = {"CLAUDE_PROJECT_DIR": str(self.repo)}
        self.assertEqual(self.hone("auto", cwd=self.repo, stdin="{}", env=env).returncode, 0)
        self.assertEqual(len(self.hone("runs", cwd=self.repo).stdout.splitlines()), 1)
        doctor = self.hone("doctor", cwd=self.repo).stdout
        self.assertIn("[WARN] plans/progress.md is left from an archived run", doctor)
        self.assertIn("fix: `hone start` removes it", doctor)

        result = self.start()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Removed plans/progress.md, left from the archived run", result.stdout)
        self.assertEqual(sorted(p.name for p in self.plans.iterdir()), ["implementation-plan.md"])
        self.assertIn("a plan that has not run yet", self.start().stdout)

    def test_progress_without_a_plan_stops_it(self):
        self.plans.mkdir()
        (self.plans / "progress.md").write_text("| Step | Status |\n|---|---|\n| S1 | done |\n", encoding="utf-8")
        result = self.start()
        self.assertEqual(result.returncode, 1)
        self.assertIn("plans/progress.md has no plan beside it", result.stderr)
