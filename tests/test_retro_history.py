"""`hone retro --history`: what every retro proposed and how the next one judged it, in short."""

from hone import retro, storage
from support import TempHomeCase

FIRST = """# Retro 2026-12-01

Runs covered: a

## Previous proposals

None: this is the first retro.

## Proposals

### R-1: a test must be able to fail

- **Problem:** tests pass whatever the code
  does.
- **Evidence:** run a, S1: "### not a heading"
- **Change:** add a rule.

### R-2: whole cents

**Problem:** amounts are floats.

**Evidence:** run a.

## Weakens a safeguard

### W-1: fewer reviews

- **Problem:** they take long.

## Watch

### not a proposal
"""
SECOND = """# Retro 2026-12-08

## Previous proposals

From 2026-12-01:

- **R-1 (a test must be able to fail): did not work.** It came back in
  2 of 3 runs.
  - Run b, S2: a detail.
- **R-2 (whole cents): worked.**

| Proposal | Mark |
|----------|:----:|
| W-1 | not applied |

## Proposals

None.
"""


class RetroHistoryTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()

    def test_prints_each_retros_proposals_and_marks_oldest_first(self):
        folder = storage.ensure("archive", "local", self.repo) / "retros"
        folder.mkdir()
        (folder / "2026-12-08.md").write_text(SECOND, encoding="utf-8")
        (folder / "2026-12-01.md").write_text(FIRST, encoding="utf-8")
        result = self.hone("retro", "--history", cwd=self.repo)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(
            result.stdout,
            "## 2026-12-01\n"
            "- R-1: a test must be able to fail — tests pass whatever the code does.\n"
            "- R-2: whole cents — amounts are floats.\n"
            "- W-1: fewer reviews — they take long.\n"
            "\n"
            "## 2026-12-08\n"
            "\n"
            "Marks for earlier proposals:\n"
            "- **R-1 (a test must be able to fail): did not work.** It came back in 2 of 3 runs.\n"
            "- **R-2 (whole cents): worked.**\n"
            "| Proposal | Mark |\n"
            "| W-1 | not applied |\n",
        )

    def test_without_a_retro(self):
        self.assertEqual(self.hone("retro", "--history", cwd=self.repo).stdout, "No retro yet.\n")

    def test_a_long_text_ends_at_a_word(self):
        self.assertEqual(retro.shortened("one two  three", limit=9), "one two …")
        self.assertEqual(retro.shortened("one\n  two", limit=9), "one two")
