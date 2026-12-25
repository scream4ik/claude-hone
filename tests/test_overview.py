"""hone finish and the overview for the team: what changed during the run is told before the archive, without the ids of
hone's own documents."""

from hone import archive
from support import TempHomeCase

PROGRESS = """\
| Step | Status | Fix rounds |
|------|--------|------------|
| S1 | done | 0 |

## Amendments

| ID | Steps | Replaces |
|----|-------|----------|
| AM-1.1 | S1 | S1 Do |

## Found

| ID | File | Problem |
|----|------|---------|
| F-1 | a.py | Tidy: a copy |
"""
REQUIREMENTS = (
    "| ID | Requirement |\n|----|-------------|\n| REQ-2 | Notes are listed. |\n| PAD-3 | The later task. |\n"
)
STORY = "# Notes: what this run will do\n\nStep S1 of REQ-2.\n"


class OverviewAtFinishTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        self.plans = self.write_run(self.repo)
        (self.plans / "progress.md").write_text(PROGRESS, encoding="utf-8")
        (self.plans / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")

    def overview(self, text):
        (self.plans / "overview.md").write_text(text, encoding="utf-8")

    def finish(self, status="done"):
        return self.hone("finish", "--status", status, cwd=self.repo)

    def test_refuses_an_overview_without_the_section_and_archives_nothing(self):
        self.overview(STORY)
        result = self.finish()
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            'Not archived: plans/overview.md has no section "## What changed against the plan"', result.stderr
        )
        self.assertIn("overview-format.md", result.stderr)
        self.assertEqual(self.hone("runs", cwd=self.repo).stdout, "")
        self.assertFalse((self.plans / ".archived").exists())

    def test_refuses_the_ids_of_hones_documents_in_the_section_only(self):
        self.overview(f"{STORY}\n{archive.AFTER_RUN}\n\nAM-1 and AM-1.1 changed S1 for REQ-2; F-1 is left.\n")
        result = self.finish()
        self.assertEqual(result.returncode, 1)
        self.assertIn("names AM-1, AM-1.1, S1, REQ-2, F-1, ids its readers do not know", result.stderr)

    def test_accepts_the_projects_own_words_and_ids(self):
        words = "PAD-3 comes later. HTTP-2, S10, S1-old and UTF-8 are no ids of this run. PostgreSQL stays."
        self.overview(f"{STORY}\n{archive.AFTER_RUN}\n\n{words}\n")
        result = self.finish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Archived as", result.stdout)

    def test_a_run_without_an_overview_or_an_abandoned_one_is_archived(self):
        self.assertEqual(self.finish().returncode, 0)
        self.overview(STORY)
        result = self.hone("finish", "--status", "abandoned", "--force", cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_later_edit_of_the_overview_reaches_the_archived_run(self):
        self.overview(f"{STORY}\n{archive.AFTER_RUN}\n\nNothing: the run followed the plan.\n")
        self.finish()
        run_id = self.hone("runs", cwd=self.repo).stdout.split()[0]
        self.overview(f"{STORY}\n{archive.AFTER_RUN}\n\nA label was corrected.\n")
        event = {"kind": "implement", "step": "X1", "plan_sha": archive.plan_sha(self.plans), "plugin_version": "1.0.0"}
        archive.record_event(event, self.repo)
        self.assertIn("A label was corrected.", self.hone("show", run_id, "overview.md", cwd=self.repo).stdout)
