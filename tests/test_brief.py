"""hone brief: what a coder or reviewer of one step reads instead of the whole plan and requirements."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from hone import brief
from support import TempHomeCase, git

PLAN = """\
# Implementation Plan: notes

- Type: feature

All paths below are relative to `packages/engine/` unless they start with `packages/`.

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-1 | Notes live in one table. | REQ-2 | user | Simple. | Two tables. |
| P-2 | A note keeps its text verbatim. | REQ-1 | architect | Exactness. | Trimming. |

## 2. Contract

### 2.1 Port

`NoteStore.add(text: str) -> int`

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | none | `notes/store.py` | `coder-engine` / engine; review: `code-reviewer-engine` |
| S2 | 1 | none | `packages/mcp/notes.py` | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: The note store

- **Covers:** REQ-1, AC-1 to AC-2
- **Depends on:** none
- **Writes:** `notes/store.py`,
  `tests/test_store.py`
- **Do:** add `NoteStore` as 2.1 says, keeping the text verbatim (P-2).
- **Done when:** `uv run pytest tests/test_store.py`

### S2: The notes endpoint

- **Covers:** REQ-2, AC-3
- **Writes:** `packages/mcp/notes.py`
- **Do:** serve the notes.

## 5. Stop conditions

- The store cannot keep text verbatim.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: A note is stored. | Lost notes. | Editing. | S1 |
| AC-2: A note keeps its spaces. | Trimmed text. | — | S1 |
| AC-3: The endpoint lists notes. | A hidden note. | Paging. | S2 |
"""

REQUIREMENTS = """\
# Requirements: notes

## 5. Functional requirements

| ID | Requirement | Status | Impact | Source |
|----|-------------|--------|--------|--------|
| REQ-1 | A note is stored as typed (D-1). | MUST | HIGH | USER |
| REQ-2 | Notes are listed. | MUST | HIGH | USER |

## 12. Decisions

| ID | Decision | Source |
|----|----------|--------|
| D-1 | Text is kept verbatim. | USER |
| D-2 | Notes are sorted by date. | USER |

## 15. Acceptance criteria

### Storage
- AC-1: Given a note, when it is added, then it is stored.
- AC-2: Given a note with leading spaces, when it is added,
  then the stored text keeps them.
- AC-3: Given two notes, when they are listed, then both show.
"""

PROGRESS = """\
# Progress

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|------|------|--------|------------|--------------|------------|-------|
| S1 | 1 | review | 0 | 1 | AM-1 | |

## Amendments

| ID | Steps | Replaces | With | Intent | Still catches | Code change |
|----|-------|----------|------|--------|---------------|-------------|
| AM-1.1 | S1 | S1 Writes | adds `notes/__init__.py` | export | the store | none |
| AM-2.1 | S2 | S2 Do | serves sorted notes (P-1) | order | listing | none |

## Cleanup

| ID | Package | Found in | File | Change | Status |
|----|---------|----------|------|--------|--------|
| CL-1 | engine | S1 review 1 | packages/engine/notes/store.py | docstring: "trims" becomes "keeps" | open |

## Found

| ID | Package | Found in | File | Problem | Status |
|----|---------|----------|------|---------|--------|
"""

CODER_REPORT = """\
STATUS: DONE
FILES CHANGED: notes/store.py, tests/test_store.py
EXTRA FILES: none
COLLATERAL: packages/engine/notes/cli.py: follows the new NoteStore.add signature
CLEANUP: none
DONE WHEN: `uv run pytest tests/test_store.py`: pass (3 passed)
TESTS: AC-1: test_add_stores_the_note
  AC-2: test_add_keeps_leading_spaces
DEVIATIONS: none
"""

REVIEW_REPORT = """\
VERDICT: CHANGES_REQUESTED
BLOCKING:
1. HIGH notes/store.py `NoteStore.add`: strips the text; keep it verbatim.
CLEANUP: none
FOUND: none
NON_BLOCKING: none
CHECKED: the store.
"""

CONFIG = {
    "packages": [
        {"name": "engine", "path": "packages/engine", "skill": "engine"},
        {"name": "api", "path": "packages/api", "skill": "api"},
        {"name": "mcp", "path": "packages/mcp"},
    ],
}


def event(kind, step, report, head):
    return {"kind": kind, "step": step, "report": report, "head": head, "report_truncated": False}


class BriefTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root, ignore_errors=True))
        plans = self.root / "plans"
        plans.mkdir()
        (plans / "implementation-plan.md").write_text(PLAN, encoding="utf-8")
        (plans / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
        (plans / "progress.md").write_text(PROGRESS, encoding="utf-8")
        for package in CONFIG["packages"]:
            (self.root / package["path"]).mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "hone.json").write_text(json.dumps(CONFIG), encoding="utf-8")
        self.log([
            event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}),
            event("review", "S1", REVIEW_REPORT, {"VERDICT": "CHANGES_REQUESTED"}),
            event("implement", "S2", "STATUS: DONE\nDONE WHEN: other step: pass\n", {"STATUS": "DONE"}),
        ])  # fmt: skip

    def log(self, events):
        lines = "".join(json.dumps(e) + "\n" for e in events)
        (self.root / "plans" / "events.jsonl").write_text(lines, encoding="utf-8")

    def brief(self, kind, step, package=None, **options):
        return brief.build(kind, step, self.root, package, **options)

    def test_the_coder_gets_the_wrong_code_the_reviewer_tries(self):
        listed = "## Wrong code to try\n\nFor each rule, the wrong code that a test must not let pass"
        for kind in ("implement", "fix", "review"):
            with self.subTest(kind):
                text = self.brief(kind, "S1")
                self.assertEqual(text.count(listed), 1)
                self.assertIn("- one member of a set the rule handles:", text)
        for kind in ("implement", "review"):
            self.assertIn('"Wrong code to try" below', self.brief(kind, "S1"))

    def test_a_fix_round_covers_the_whole_mechanism_also_for_a_continued_coder(self):
        rule = "find every case of that\n  mechanism in the step, fix each, and list them under DEVIATIONS."
        for resumed in (False, True):
            self.assertIn(rule, brief.build("fix", "S1", self.root, resumed=resumed))

    def test_implement_holds_the_rules_and_only_what_the_step_needs(self):
        text = self.brief("implement", "S1")
        self.assertTrue(text.startswith("# Brief: implement step S1\n"))
        self.assertIn("You implement step S1 of plans/implementation-plan.md.", text)
        self.assertIn("Load the engine skill.", text)
        self.assertIn("`grep -rnw <name> packages/engine` must find a user", text)
        self.assertIn("All paths below are relative to `packages/engine/`", text)  # the plan's header
        self.assertIn("- **Do:** add `NoteStore` as 2.1 says", text)
        self.assertNotIn("serve the notes", text)  # the other step
        self.assertIn("`NoteStore.add(text: str) -> int`", text)  # the contract
        self.assertNotIn("The store cannot keep text verbatim", text)  # section 5 is the orchestrator's
        # Covers, with the range expanded, and the IDs the covered requirements refer to.
        self.assertIn("| REQ-1 | A note is stored as typed (D-1).", text)
        self.assertIn("| D-1 | Text is kept verbatim.", text)
        self.assertIn("  then the stored text keeps them.", text)  # AC-2 with its continuation line
        for absent in ("| REQ-2 |", "| D-2 |", "AC-3: Given two notes", "| AC-3:"):
            self.assertNotIn(absent, text)
        self.assertIn("| AC-1: A note is stored. | Lost notes. | Editing. | S1 |", text)
        self.assertIn("| AC-2: A note keeps its spaces.", text)
        self.assertIn("| P-2 | A note keeps its text verbatim.", text)
        self.assertNotIn("| P-1 |", text)
        self.assertIn("| AM-1.1 | S1 | S1 Writes |", text)
        self.assertNotIn("AM-2.1", text)
        self.assertIn('## Cleanup items\n\nCL-1: packages/engine/notes/store.py: docstring: "trims" becomes', text)
        self.assertIn("Deleting a test is never collateral.", text)
        self.assertTrue(text.rstrip().endswith("BLOCKER: <only when BLOCKED: what failed in the environment>"))
        self.assertNotIn("{", text.split("## The plan's header")[0])  # every placeholder of the rules is filled

    def test_review_carries_the_coders_lines_and_the_paths_to_review(self):
        text = self.brief("review", "S1")
        self.assertIn("You review step S1 of plans/implementation-plan.md.", text)
        self.assertIn("- Apply the engine skill.", text)
        self.assertIn("- **Writes:** `notes/store.py`,\n  `tests/test_store.py`", text)
        self.assertIn("COLLATERAL (implement): packages/engine/notes/cli.py: follows the new NoteStore.add", text)
        self.assertIn("The files of the cleanup items above.", text)
        self.assertIn('CL-1: packages/engine/notes/store.py: docstring: "trims" becomes "keeps"', text)
        self.assertIn("## The coder's DONE WHEN lines\n\n`uv run pytest tests/test_store.py`: pass (3 passed)", text)
        self.assertIn("AC-1: test_add_stores_the_note\n  AC-2: test_add_keeps_leading_spaces", text)
        self.assertNotIn("other step: pass", text)
        self.assertTrue(text.rstrip().endswith("you accept each deviation the coder reported; no findings>"))

    def test_fix_takes_the_issues_of_the_last_review_only_while_it_is_the_newest_report(self):
        text = self.brief("fix", "S1")
        self.assertIn("## Issues of the last review\n\n1. HIGH notes/store.py `NoteStore.add`: strips the text", text)
        self.assertIn("## Files already reported under EXTRA FILES and COLLATERAL\n\nCOLLATERAL (implement):", text)
        self.assertIn("STATUS: DONE | PLAN_DEFECT | BLOCKED", text)

        self.log([
            event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}),
            event("review", "S1", REVIEW_REPORT, {"VERDICT": "CHANGES_REQUESTED"}),
            event("fix", "S1", CODER_REPORT, {"STATUS": "DONE"}),
        ])  # fmt: skip
        text = self.brief("fix", "S1")
        self.assertIn("## Issues of the last review\n\nNone: the changes requested are all in the message", text)

    def test_a_step_without_a_skill_and_an_extra_step(self):
        text = self.brief("implement", "S2")
        self.assertIn("Apply the project's CLAUDE.md; the package has no skill.", text)
        self.assertIn("`grep -rnw <name> packages/mcp`", text)  # the package its Writes name

        text = self.brief("implement", "X1", package="api")
        self.assertIn("Step X1 is not in the plan: it is an extra step", text)
        self.assertIn("Load the api skill.", text)
        self.assertIn("## Cleanup items\n\nNone.", text)

    def test_the_review_of_an_extra_step_gets_the_text_its_coder_was_sent(self):
        coder = event("implement", "X1", CODER_REPORT, {"STATUS": "DONE"})
        coder["step_text"] = "Do: fix F-1 in notes/store.py.\n**Writes:** `notes/store.py`, `tests/test_store.py`"
        self.log([coder])
        for kind in ("review", "fix"):
            text = self.brief(kind, "X1", package="api")
            self.assertIn(
                "## Step X1 (an extra step: its text, as the orchestrator sent it to the step's coder)\n\n"
                "Do: fix F-1 in notes/store.py.",
                text,
            )
            self.assertNotIn("is not in the plan", text)
        self.assertIn("Writes of step X1 (", text := self.brief("review", "X1", package="api"))
        self.assertIn("`notes/store.py`, `tests/test_store.py`", text.split("## Paths to review", 1)[1])

    def test_only_an_extra_step_may_go_beyond_its_writes(self):
        rule = "Step X1 is an extra step: it fixes what the run found"
        for kind, resumed in (("implement", False), ("fix", False), ("fix", True), ("review", False)):
            with self.subTest(kind=kind, resumed=resumed):
                rules = self.brief(kind, "X1", package="api", resumed=resumed).split("\n## ")[0]
                self.assertIn(rule, rules)
                self.assertIn("EXTRA FILES with the reason", rules)
                self.assertIn("the same mistake elsewhere in the package belongs to the step", rules)
                self.assertNotIn("is an extra step", self.brief(kind, "S1", resumed=resumed))

    def test_a_step_added_during_the_run_comes_from_added_steps(self):
        (self.root / "plans" / "added-steps.md").write_text(
            "# Added steps\n\n"
            "## RP-1: measure before reworking the store (from step S1)\n\n"
            "| Step | Wave | Depends on | Writes | Agent / skill |\n"
            "|------|------|------------|--------|---------------|\n"
            "| N1 | after S1 | S1 | `plans/bench/` | `hone:coder` / api; review: `hone:code-reviewer` |\n\n"
            "### N1: Measure the store\n\n"
            "- **Covers:** REQ-1\n"
            "- **Writes:** `plans/bench/store.json`\n"
            "- **Do:** time `NoteStore.add` on a warm and a cold process.\n"
            "- **Done when:** `plans/bench/store.json` exists\n\n"
            "### N10: Not this one\n\n"
            "- **Do:** something else.\n",
            encoding="utf-8",
        )
        text = self.brief("review", "N1")
        self.assertNotIn("is an extra step", text)  # the arbiter planned it, with the code read
        self.assertIn("## Step N1 (added during the run, in plans/added-steps.md)", text)
        self.assertIn("- **Do:** time `NoteStore.add` on a warm and a cold process.", text)
        self.assertNotIn("something else", text)
        self.assertIn("- Apply the api skill.", text)  # from its row of the added steps' graph
        self.assertIn("Writes of step N1 (added during the run, in plans/added-steps.md)", text)
        self.assertIn("| REQ-1 | A note is stored as typed (D-1).", text)
        self.assertNotIn("is not in the plan", text)

    def test_a_note_after_a_field_name_does_not_hide_the_field(self):
        noted = CODER_REPORT.replace("DONE WHEN:", "DONE WHEN (all run after the last edit):").replace(
            "TESTS:", "TESTS (new and changed):"
        )
        self.log([event("implement", "S1", noted, {"STATUS": "DONE"})])
        text = self.brief("review", "S1")
        self.assertIn("## The coder's DONE WHEN lines\n\n`uv run pytest tests/test_store.py`: pass (3 passed)\n", text)
        self.assertIn("AC-1: test_add_stores_the_note\n  AC-2: test_add_keeps_leading_spaces", text)

    def test_a_note_after_a_comma_does_not_hide_the_field(self):
        noted = CODER_REPORT.replace("DONE WHEN:", "DONE WHEN, each a whole run after my last edit:").replace(
            "TESTS:", "TESTS, new and changed:"
        )
        self.log([event("implement", "S1", noted, {"STATUS": "DONE"})])
        text = self.brief("review", "S1")
        self.assertIn("## The coder's DONE WHEN lines\n\n`uv run pytest tests/test_store.py`: pass (3 passed)\n", text)
        self.assertIn("## The coder's TESTS lines\n\nAC-1: test_add_stores_the_note\n", text)
        # A comma with no colon after it on the line is text of the field above.
        self.assertEqual(brief.report_field("DONE WHEN: a\nTESTS, all of them, pass\nDEVIATIONS: none\n", "DONE WHEN"),
                         "a\nTESTS, all of them, pass")  # fmt: skip

    def test_a_field_name_alone_on_its_line_starts_the_field_without_its_colon(self):
        bare = CODER_REPORT.replace("DONE WHEN: ", "DONE WHEN\n").replace("TESTS: ", "TESTS\n")
        self.log([event("implement", "S1", bare, {"STATUS": "DONE"})])
        text = self.brief("review", "S1")
        self.assertIn("## The coder's DONE WHEN lines\n\n`uv run pytest tests/test_store.py`: pass (3 passed)\n", text)
        self.assertIn("## The coder's TESTS lines\n\nAC-1: test_add_stores_the_note\n", text)
        # A line that only starts with a field's name is text of the field above it.
        self.assertEqual(brief.report_field("DONE WHEN: a\nTESTS pass too\nDEVIATIONS: none\n", "DONE WHEN"),
                         "a\nTESTS pass too")  # fmt: skip

    def test_a_coder_that_stopped_again_after_its_report_keeps_its_report(self):
        coder = {**event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}), "agent_id": "c1"}
        again = {**event("implement", "S1", "Done.", {}), "agent_id": "c1"}
        self.log([coder, again])
        text = self.brief("review", "S1")
        self.assertIn("## The coder's DONE WHEN lines\n\n`uv run pytest tests/test_store.py`: pass (3 passed)", text)

    def test_a_continued_coder_gets_only_what_may_have_changed(self):
        text = brief.build("fix", "S1", self.root, resumed=True)
        self.assertTrue(text.startswith("# Brief: fix step S1, continued\n"))
        self.assertIn("Your first brief in this conversation still holds", text)
        self.assertIn("| AM-1.1 | S1 | S1 Writes |", text)
        self.assertIn('CL-1: packages/engine/notes/store.py: docstring: "trims" becomes "keeps"', text)
        self.assertIn("## Issues of the last review\n\n1. HIGH notes/store.py `NoteStore.add`: strips the text", text)
        self.assertIn("COLLATERAL (implement): packages/engine/notes/cli.py", text)
        for absent in (
            "- **Do:**",
            "NoteStore.add(text: str)",
            "| REQ-1 |",
            "Deleting a test is never collateral.",
            "STATUS: DONE | PLAN_DEFECT | BLOCKED",
        ):
            self.assertNotIn(absent, text)

    def test_a_review_after_a_fix_round_gets_the_diff_since_the_last_review(self):
        def git(*args):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)

        store = self.root / "packages" / "engine" / "notes" / "store.py"
        store.parent.mkdir()
        store.write_text("text = raw.strip()\n", encoding="utf-8")
        git("init", "-q")
        git("add", "packages")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        store.write_text("text = raw.strip()\nkept = 1\n", encoding="utf-8")
        self.log([event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"})])

        first = self.brief("review", "S1")
        self.assertNotIn("late test gap", first.lower())  # a first review blocks every gap
        self.assertNotIn("## Changes since the last review", first)
        self.assertTrue((self.root / "plans" / "reviewed.json").exists())

        self.log([
            event("implement", "S1", CODER_REPORT, {"STATUS": "DONE"}),
            event("review", "S1", REVIEW_REPORT, {"VERDICT": "CHANGES_REQUESTED"}),
            event("fix", "S1", CODER_REPORT, {"STATUS": "DONE"}),
        ])  # fmt: skip
        store.write_text("text = raw\nkept = 1\n", encoding="utf-8")
        (store.parent / "verbatim.py").write_text("KEEP = True\n", encoding="utf-8")  # a new, untracked file
        for _ in range(2):  # the brief of the same review, run twice, shows the same diff
            text = self.brief("review", "S1")
            self.assertIn("This review of step S1 follows a fix round or an amendment.", text)
            self.assertIn("A late test gap is not BLOCKING", text)
            self.assertIn("changes only tests, test helpers or docs, the review is narrow", text)
            self.assertIn("## The last review\n\nVERDICT: CHANGES_REQUESTED\nBLOCKING: 1. HIGH notes/store.py", text)
            diff = text.split("## Changes since the last review")[1]
            self.assertIn("-text = raw.strip()\n+text = raw\n", diff)
            self.assertIn("+KEEP = True", diff)
            self.assertNotIn("+kept = 1", diff)  # reviewed already
        self.assertEqual(
            subprocess.run(
                ["git", "diff", "--cached", "--name-only"], cwd=self.root, capture_output=True, text=True, check=False
            ).stdout,
            "",
        )  # the index is untouched

    def test_a_step_carries_its_open_cleanup_items_and_its_packages_last_step_all_of_the_package(self):
        plans = self.root / "plans"
        s2 = "| S2 | 1 | none | `packages/mcp/notes.py` | `hone:coder` / —; review: `hone:code-reviewer` |"
        s3 = "| S3 | 2 | S1 | `notes/verify.py` | `coder-engine` / engine; review: `code-reviewer-engine` |"
        (plans / "implementation-plan.md").write_text(PLAN.replace(s2, f"{s2}\n{s3}"), encoding="utf-8")
        more = (
            "| CL-2 | engine | S3 review 1 | packages/engine/notes/verify.py | a stale comment | open |\n"
            "| CL-3 | engine | S1 review 2 | packages/engine/notes/store.py | a typo | fixed |\n"
            "| CL-4 | api | S7 review 1 | packages/api/notes.py | a stale name | open |\n"
            "| CL-5 | engine | S10 review 1 | packages/engine/notes/ten.py | a stale doc line | open |\n"
        )
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        (plans / "progress.md").write_text(PROGRESS.replace(cl1, cl1 + more), encoding="utf-8")

        def items(text):
            return text.split("## Cleanup items\n\n")[1].split("\n\n")[0].splitlines()

        own = items(self.brief("fix", "S1"))  # S1 is not the engine's last step: S3 is
        self.assertEqual(own, ['CL-1: packages/engine/notes/store.py: docstring: "trims" becomes "keeps"'])
        last = items(self.brief("implement", "S3"))
        self.assertEqual([line.split(":")[0] for line in last], ["CL-1", "CL-2", "CL-5"])
        self.assertIn("The files of the cleanup items above.", self.brief("review", "S3"))
        self.assertEqual(items(self.brief("implement", "S2")), ["None."])

    def test_the_review_gets_the_items_its_coder_fixed_since_the_last_review(self):
        plans = self.root / "plans"
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        rows = "".join(
            f"| CL-{n} | mcp | S0 | packages/mcp/{n}.py | {change} | fixed |\n"
            for n, change in ((1, "a"), (2, "b"), (3, "Tests: c"))
        )
        (plans / "progress.md").write_text(PROGRESS.replace(cl1, rows), encoding="utf-8")

        def coder(said):
            return event("fix", "S2", f"STATUS: DONE\nCLEANUP: {said}\nDONE WHEN: all pass\n", {"STATUS": "DONE"})

        review = event("review", "S2", "VERDICT: APPROVED\n", {"VERDICT": "APPROVED"})
        found = event("review", "S0", "VERDICT: APPROVED\nCLEANUP:\n1. Tests: `<` for `<=` passes\n", {})
        for events, items in (
            ([coder("CL-1: fixed")], [1]),
            ([coder("- CL-1: fixed\n- CL-3: fixed")], [1, 3]),
            ([coder("CL-1 to CL-3 fixed")], [1, 2, 3]),
            ([coder("CL-1: fixed"), review, coder("CL-2: fixed")], [2]),
            ([coder("CL-1: fixed"), review], []),
            ([coder("none (CL-1 is not of this step)")], []),
            ([event("fix", "S1", "CLEANUP: CL-1: fixed", {})], []),
            ([], []),
        ):
            with self.subTest(events):
                self.log([*events, found])
                text = self.brief("review", "S2")
                self.assertEqual([n for n in (1, 2, 3) if f"\nCL-{n}: packages/mcp/{n}.py: " in text], items)
                self.assertEqual("The files of the cleanup items above." in text, bool(items))
                self.assertEqual("`<` for `<=` passes" in text, 3 in items)  # the gap in the review's words
                self.assertIn("## Cleanup items\n\nNone.", self.brief("fix", "S2"))

    def test_the_step_that_closes_a_test_gap_gets_the_reviews_words_even_when_the_last_step_was_left(self):
        plans = self.root / "plans"
        s2 = "| S2 | 1 | none | `packages/mcp/notes.py` | `hone:coder` / —; review: `hone:code-reviewer` |"
        s3 = "| S3 | 2 | S1 | `notes/a.py` | `coder-engine` / engine; review: `code-reviewer-engine` |"
        s4 = "| S4 | 3 | S1 | `notes/b.py` | `coder-engine` / engine; review: `code-reviewer-engine` |"
        (plans / "implementation-plan.md").write_text(PLAN.replace(s2, f"{s2}\n{s3}\n{s4}"), encoding="utf-8")
        said = (
            "1. Tests: LOW. `add` keeps the order, and no test catches\n  `sorted(notes)`. Add a case with two notes."
        )
        report = f"VERDICT: APPROVED\nBLOCKING: none\nCLEANUP: {said}\nFOUND: none\n"
        with open(plans / "events.jsonl", "a", encoding="utf-8") as events:
            events.write(json.dumps(event("review", "S1", report, {"VERDICT": "APPROVED"})) + "\n")
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        gap = "| CL-1 | engine | S1 review 1 | packages/engine/tests/test_store.py | Tests: the order | open |\n"
        s1 = "| S1 | 1 | review | 0 | 1 | AM-1 | |\n"
        rows = s1.replace("review", "done") + "| S4 | 3 | left: later | 0 | 0 | | |\n"
        for progress, carrier, other in (
            (PROGRESS.replace(cl1, gap), "S4", "S3"),
            (PROGRESS.replace(cl1, gap).replace(s1, rows), "S3", "S4"),
        ):
            (plans / "progress.md").write_text(progress, encoding="utf-8")
            for kind in ("implement", "review"):
                with self.subTest(carrier=carrier, kind=kind):
                    text = self.brief(kind, carrier)
                    self.assertIn("CL-1: packages/engine/tests/test_store.py: Tests: the order\n", text)
                    self.assertIn(f"The review of step S1 on them:\n\n{said}", text)
                    self.assertNotIn("The review of step S1 on them:", self.brief(kind, other))
        (plans / "progress.md").write_text(PROGRESS.replace(cl1, gap.replace("open", "fixed")), encoding="utf-8")
        self.assertNotIn("on them:", self.brief("implement", "S4"))

    def test_a_step_that_writes_nothing_belongs_to_the_package_of_the_steps_before_it(self):
        plans = self.root / "plans"
        s2 = "| S2 | 1 | none | `packages/mcp/notes.py` | `hone:coder` / —; review: `hone:code-reviewer` |"
        agents = "`hone:coder` / —; review: `hone:code-reviewer` |"
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        item = "| CL-1 | mcp | S2 review 1 | packages/mcp/notes.py | Tests: the order | open |\n"
        (plans / "progress.md").write_text(PROGRESS.replace(cl1, item), encoding="utf-8")
        for rows, step, carries in (
            (f"| S3 | 2 | S2 | none | {agents}", "S3", True),
            (f"| S3 | 2 | S2 | none (verification) | {agents}\n| S4 | 3 | S2, S3 | None | {agents}", "S4", True),
            (f"| S3 | 2 | S1, S2 | none | {agents}", "S3", True),  # S1's package has a skill, which S3 would name
            (f"| S3 | 2 | S1, S2 | none | {agents.replace('—', 'other')}", "S3", False),  # a skill of no package
            (f"| S3 | 1 | none | `README.md` | {agents}\n| S4 | 2 | S2, S3 | none | {agents}", "S4", False),
            (f"| S3 | 2 | S2 | `README.md` | {agents}", "S3", False),  # a file of no package
            (f"| S3 | 2 | S4 | none | {agents}\n| S4 | 2 | S3 | none | {agents}", "S4", False),  # a circle
        ):
            with self.subTest(rows):
                (plans / "implementation-plan.md").write_text(PLAN.replace(s2, f"{s2}\n{rows}"), encoding="utf-8")
                self.assertEqual("CL-1: packages/mcp/notes.py" in self.brief("implement", step), carries)
                self.assertEqual("`grep -rnw <name> packages/mcp`" in self.brief("implement", step), carries)

    def test_a_step_that_writes_nothing_after_two_packages_without_a_skill_has_no_package(self):
        packages = [{"name": name, "path": f"packages/{name}"} for name in ("engine", "mcp")]
        rows = {
            "S1": {"writes": "`packages/engine/a.py`"},
            "S2": {"writes": "`packages/mcp/b.py`"},
            "S3": {"writes": "none", "depends on": "S1, S2"},
        }
        self.assertIsNone(brief.row_package(packages, rows, "S3"))

    def test_the_last_step_of_the_only_package_carries_an_item_under_any_package_name(self):
        plans = self.root / "plans"
        config = {"packages": [{"name": "notes", "path": "."}]}
        (self.root / ".claude" / "hone.json").write_text(json.dumps(config), encoding="utf-8")
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        other = cl1.replace("| engine |", "| the engine |")
        (plans / "progress.md").write_text(PROGRESS.replace(cl1, other), encoding="utf-8")
        self.assertIn("CL-1: packages/engine/notes/store.py", self.brief("implement", "S2"))

    def test_a_cleanup_item_with_a_pipe_in_its_code_reaches_the_brief(self):
        cl1 = next(line for line in PROGRESS.splitlines(keepends=True) if line.startswith("| CL-1 |"))
        piped = "| CL-1 | engine | S1 review 1 | packages/engine/notes/store.py | `a || b` becomes `a or b` | open |\n"
        (self.root / "plans" / "progress.md").write_text(PROGRESS.replace(cl1, piped), encoding="utf-8")
        self.assertIn("CL-1: packages/engine/notes/store.py: `a || b` becomes `a or b`", self.brief("fix", "S1"))

    def test_a_packages_own_agent_gets_the_projects_additions_in_its_brief(self):
        own = json.loads(json.dumps(CONFIG))
        own["packages"][0].update(coder="coder-engine", reviewer="code-reviewer-engine")
        (self.root / ".claude" / "hone.json").write_text(json.dumps(own), encoding="utf-8")
        additions = self.root / ".claude" / "hone"
        additions.mkdir()
        (additions / "coder.md").write_text("# Coder\n\n- Name each fixture after its table.\n", encoding="utf-8")
        (additions / "code-reviewer.md").write_text("- Every test has a docstring.\n", encoding="utf-8")
        coder = "## The project's additions to your instructions (.claude/hone/coder.md)"
        reviewer = "## The project's additions to your instructions (.claude/hone/code-reviewer.md)"
        follow = "Follow them as part of these instructions."
        for kind in ("implement", "fix"):
            text = self.brief(kind, "S1")
            self.assertIn(f"{coder}\n\n{follow}\n\n# Coder\n\n- Name each fixture after its table.\n", text)
            self.assertNotIn(reviewer, text)
        text = self.brief("review", "S1")
        self.assertIn(f"{reviewer}\n\n{follow}\n\n- Every test has a docstring.\n", text)
        self.assertNotIn(coder, text)
        # The plugin's agents read the files themselves, and a continued coder holds its first brief.
        for kind in ("implement", "review"):
            self.assertNotIn("The project's additions", self.brief(kind, "S2"))
        self.assertNotIn("The project's additions", brief.build("fix", "S1", self.root, resumed=True))

    def test_without_a_plan_there_is_nothing_to_brief(self):
        (self.root / "plans" / "implementation-plan.md").unlink()
        with self.assertRaises(SystemExit) as stop:
            self.brief("implement", "S1")
        self.assertIn("No plans/implementation-plan.md", str(stop.exception))


STAGED = "## Done when and the steps before this one"


class StagedStepsTest(TempHomeCase):
    """A Done when that compares with HEAD fails on the approved steps, which are staged: the brief says so."""

    def setUp(self):
        super().setUp()
        self.repo = self.make_repo()
        (self.repo / "plans").mkdir()
        for name in ("store.py", "cli.py", "old.py"):
            self.write(f"notes/{name}", "a = 1\n")
        git("add", "notes", cwd=self.repo)
        git("commit", "-qm", "notes", cwd=self.repo)

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def stage(self, name, text="a = 2\n"):
        self.write(name, text)
        git("add", name, cwd=self.repo)

    def brief(self, done_when, kind="implement", amendments="", **options):
        plan = PLAN.replace("`uv run pytest tests/test_store.py`", done_when)
        (self.repo / "plans" / "implementation-plan.md").write_text(plan, encoding="utf-8")
        if amendments:
            table = PROGRESS.split("| AM-1.1")[0] + amendments + "\n"
            (self.repo / "plans" / "progress.md").write_text(table, encoding="utf-8")
        return brief.build(kind, "S1", self.repo, **options)

    def test_a_check_against_head_names_the_files_that_are_staged(self):
        self.stage("notes/store.py")
        done_when = "`git diff --exit-code HEAD -- notes` prints nothing."
        for kind, options in (("implement", {}), ("fix", {}), ("fix", {"resumed": True}), ("review", {})):
            with self.subTest(kind, **options):
                text = self.brief(done_when, kind, **options)
                self.assertIn(STAGED, text)
                self.assertIn("\n- `git diff --exit-code HEAD -- notes`: notes/store.py\n", text)
                self.assertIn("is run without `HEAD`", text)

    def test_nothing_is_said_when_no_staged_file_is_named(self):
        self.stage("notes/store.py")
        self.write("notes/cli.py", "a = 3\n")  # this step's own work, not staged
        for done_when in (
            "`git diff --exit-code HEAD -- notes/cli.py`",
            "`git diff --exit-code HEAD -- notes ':(exclude)notes/store.py'`",
            "`git diff --exit-code -- notes`",
            "`git diff --exit-code HEAD~1 -- notes`",
            "`git diff HEAD -- notes/cli.py | grep notes/store.py`",
            "\n  ```sh\n  git diff --exit-code HEAD -- notes/cli.py\n  ruff check notes/store.py\n  ```",
            "`git log HEAD -- notes`",
            "`ruff check $(git diff --name-only HEAD -- notes)`",
            "git diff --exit-code HEAD -- notes, in prose",
            "`git diff HEAD -- 'notes`",
            "`git -C missing diff --exit-code HEAD -- notes`",
        ):
            with self.subTest(done_when):
                self.assertNotIn(STAGED, self.brief(done_when))

    def test_a_check_against_head_names_the_cleanup_items_it_covers(self):
        table = PROGRESS.split("| CL-1 |")[0]
        for file, paths, folder, named in (
            ("notes/store.py", "notes", "", True),
            ("`notes/store.py` (module docstring)", "notes/store.py", "", True),
            ("notes/store.py", "'notes/*.py'", "", True),
            ("notes/store.py", "store.py", "-C notes ", True),
            ("notes/store.py", ".", "", True),
            ("notes/store.py", "notes/cli.py", "", False),
            ("notes/store.py", "notes/sto", "", False),
        ):
            with self.subTest(file, paths=paths):
                row = f"| CL-1 | engine | S1 review 1 | {file} | docstring: wrong | open |\n"
                (self.repo / "plans" / "progress.md").write_text(table + row, encoding="utf-8")
                command = f"git {folder}diff --exit-code HEAD -- {paths}"
                line = f"\n- `{command}`: the file of CL-1\n"
                self.assertEqual(line in self.brief(f"`{command}`"), named)

    def test_the_reviewer_reads_what_the_step_itself_changed_there(self):
        self.stage("notes/store.py")
        self.write("notes/cli.py", "a = 3\n")
        command = "git diff --exit-code HEAD -- notes"
        self.assertIn(f"\n- `{command}`: notes/cli.py, notes/store.py\n", self.brief(f"`{command}`", "review"))
        self.assertIn(f"\n- `{command}`: notes/store.py\n", self.brief(f"`{command}`"))

    def test_the_command_is_found_as_plans_write_it(self):
        self.stage("notes/store.py")
        for done_when in (
            "`rtk git diff --exit-code HEAD -- notes/store.py`",
            "`git diff -U0 HEAD -- notes/store.py | grep '^-'` prints nothing",
            "`make lint && git diff --quiet HEAD -- notes/store.py; echo $?`",
            "`git diff --exit-code HEAD\n  -- notes/store.py` prints nothing",
            "\n  ```sh\n  make lint\n  git diff --exit-code HEAD -- notes/store.py\n  make test\n  ```",
            "`git diff --exit-code HEAD -- 'notes/*.py'`",
            "`git -C notes diff --exit-code HEAD -- store.py`",
        ):
            with self.subTest(done_when):
                text = self.brief(done_when)
                self.assertIn(STAGED, text)
                self.assertRegex(text, r"(?m)^- `[^`\n]+`: notes/store\.py$")

    def test_a_file_moved_away_shows_and_a_long_list_is_cut(self):
        git("mv", "notes/old.py", "new.py", cwd=self.repo)
        self.assertIn(": notes/old.py\n", self.brief("`git diff --exit-code HEAD -- notes`"))
        for n in range(11):
            self.stage(f"many/{n:02}.py")
        text = self.brief("`git diff --exit-code HEAD -- many`")
        self.assertIn("many/09.py and 1 more\n", text)
        self.assertNotIn("many/10.py", text)

    def test_an_amendment_takes_a_command_out_or_brings_one(self):
        self.stage("notes/store.py")
        head, index = "`git diff --exit-code HEAD -- notes`", "`git diff --exit-code -- notes`"
        row = "| AM-1.1 | {} | {} passes | {} passes | intent | catches | none |"
        self.assertNotIn(STAGED, self.brief(head, amendments=row.format("S1", head, index)))
        self.assertIn(STAGED, self.brief(index, amendments=row.format("S1", index, head)))
        self.assertIn(STAGED, self.brief(head, amendments=row.format("S2", head, index)))
        piped = "`git diff HEAD -- notes {} wc -l`"  # a table cell escapes the pipe
        self.assertNotIn(STAGED, self.brief(piped.format("|"), amendments=row.format("S1", piped.format("\\|"), index)))

    def test_an_extra_steps_logged_text_is_read_too(self):
        self.stage("notes/store.py")
        sent = "Implement step X1.\nWrites: notes/cli.py\nDone when: `git diff HEAD -- notes/store.py` is empty"
        logged = {**event("implement", "X1", CODER_REPORT, {"STATUS": "DONE"}), "step_text": sent}
        (self.repo / "plans" / "events.jsonl").write_text(json.dumps(logged) + "\n", encoding="utf-8")
        self.brief("`make test`")
        self.assertIn(STAGED, brief.build("review", "X1", self.repo))


class BriefCommandTest(TempHomeCase):
    def test_brief_runs_from_the_command_line(self):
        repo = self.make_repo()
        plans = repo / "plans"
        plans.mkdir()
        (plans / "implementation-plan.md").write_text(PLAN, encoding="utf-8")
        result = self.hone("brief", "implement", "S1", cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("# Brief: implement step S1", result.stdout)
        self.assertIn("- **Do:** add `NoteStore` as 2.1 says", result.stdout)
        self.assertIn("## Amendments in force for this step (plans/progress.md)\n\nNone.", result.stdout)

    def test_each_brief_gives_its_agent_a_temporary_folder_of_its_own(self):
        repo = self.make_repo()
        (repo / "plans").mkdir()
        (repo / "plans" / "implementation-plan.md").write_text(PLAN, encoding="utf-8")
        outside = self.tmp / "outside"
        outside.mkdir()
        env = {name: str(outside) for name in ("TMPDIR", "TEMP", "TMP")}
        names = []
        for args in (["implement"], ["implement"], ["fix"], ["fix", "--resumed"], ["review"]):
            result = self.hone("brief", args[0], "S1", *args[1:], cwd=repo, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            [command] = re.findall(r"## Your folder for temporary files\n\n.+\n\n    (.+)\n", result.stdout)
            [name] = re.findall(r'^mkdir -p "\$TMPDIR/(hone-S1-\w+)" && echo "\$TMPDIR/\1"$', command)
            names.append(name)
            # hone can run outside the sandbox of the agent's commands, so a path of its own would be of no use to them.
            self.assertNotIn(str(outside), result.stdout)
        self.assertEqual(len(set(names)), len(names))
        self.assertEqual(list(outside.iterdir()), [])

    @unittest.skipUnless(shutil.which("sh") and os.name == "posix", "needs a POSIX shell")
    def test_the_command_of_the_brief_makes_the_folder_where_the_agent_can_write(self):
        inside = self.tmp / "in side"
        inside.mkdir()
        name = brief.temp_name("S1")
        [command] = [line.strip() for line in brief.temp_note(name) if line.startswith("    ")]
        for _ in range(2):  # a second time, the folder is there
            env = {**os.environ, "TMPDIR": str(inside)}
            result = subprocess.run(["sh", "-c", command], check=False, env=env, capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout.strip()), (0, str(inside / name)), result.stderr)
            self.assertTrue((inside / name).is_dir())

    def test_a_step_id_makes_a_valid_folder_name(self):
        self.assertRegex(brief.temp_name("S1/a b"), r"^hone-S1-a-b-\w+$")


if __name__ == "__main__":
    unittest.main()
