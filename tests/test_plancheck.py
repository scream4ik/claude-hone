"""hone check-plan: the mechanical items of the architect's self-check."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from hone import plancheck
from support import TempHomeCase, git

PLAN = """\
# Implementation Plan: notes

- Type: feature

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-1 | Notes live in one table. | REQ-2 | user | Simple. | Two tables. |
| P-2 | A note keeps its text verbatim. | REQ-1 | architect (user informed) | Exactness. | — |

## 2. Contract

`NoteStore.add(text: str) -> int`
`GET /notes -> list[str]`

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | none | `notes/store.py`, `tests/test_store.py` | `coder-engine` / engine; review: `code-reviewer-engine` |
| S2 | 2 | S1 | `packages/mcp/notes.py` | `hone:coder` / — (no skill); review: `hone:code-reviewer` |

## 4. Steps

### S1: The note store

- **Covers:** REQ-1, AC-1 to AC-2
- **Depends on:** none
- **Writes:** `notes/store.py`, `tests/test_store.py`
- **Do:** add `NoteStore`.
- **Done when:** `uv run pytest tests/test_store.py`

### S2: The notes endpoint

- **Covers:** REQ-2, AC-3
- **Depends on:** S1
- **Writes:** `packages/mcp/notes.py`
- **Do:** serve the notes.
- **Done when:** `uv run pytest`

## 5. Stop conditions

- The store cannot keep text verbatim.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Met by | Step(s) |
|----|----------|----------------|--------|---------|
| AC-1: A note is stored. | Lost notes. | Editing. | `NoteStore.add` | S1 |
| AC-2: A note keeps its spaces. | Trimmed text. | — | `NoteStore.add`, P-2 | S1 |
| AC-3: The endpoint lists notes. | A hidden note. | Paging. | `GET /notes`, P-1 | S2 |

## 7. Out of scope

- Editing notes.
"""

REQUIREMENTS = """\
# Requirements: notes

| ID | Requirement |
|----|-------------|
| REQ-1 | A note is stored as typed. |
| REQ-2 | Notes are listed. |

- AC-1: Given a note, when it is added, then it is stored.
- AC-2: Given a note with spaces, when it is added, then it keeps them.
- AC-3: Given two notes, when they are listed, then both show.
"""

CONFIG = {
    "packages": [
        {"name": "engine", "path": "packages/engine", "skill": "engine", "coder": "coder-engine",
         "reviewer": "code-reviewer-engine"},
        {"name": "mcp", "path": "packages/mcp"},
    ],
}  # fmt: skip


class CheckPlanTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / "plans").mkdir()
        for package in CONFIG["packages"]:
            (self.root / package["path"]).mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / ".claude" / "hone.json").write_text(json.dumps(CONFIG), encoding="utf-8")
        (self.root / ".claude" / "agents").mkdir()
        for agent in ("coder-engine", "code-reviewer-engine"):
            definition = self.root / ".claude" / "agents" / f"{agent}.md"
            definition.write_text(f"---\nname: {agent}\n---\n", encoding="utf-8")
        (self.root / "plans" / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")

    def check(self, plan=PLAN):
        (self.root / "plans" / "implementation-plan.md").write_text(plan, encoding="utf-8")
        return plancheck.check(self.root)

    def test_a_sound_plan_has_no_problems_and_lists_its_counts(self):
        problems, look_at, builds_on, left = self.check()
        self.assertEqual(problems, [])
        self.assertEqual(len(look_at), 1)
        self.assertRegex(look_at[0], r"^9: two: \| P-1 \| Notes live in one table\.")
        self.assertEqual((builds_on, left), ([], []))

    def test_each_mechanical_failure_is_reported(self):
        plan = (PLAN
                .replace("- **Done when:** `uv run pytest`\n", "")  # S2 loses a field
                .replace("| S2 | 2 | S1 |", "| S2 | 1 | S1 |")  # the same wave as its dependency
                .replace("`packages/mcp/notes.py` | `hone:coder`", "`notes/store.py` | `hone:coder`")  # S1's file
                .replace("review: `hone:code-reviewer` |", "review: `money-reviewer` |")
                .replace("| user | Simple. | Two tables. |", "| the team | Simple. | |")
                .replace("| AC-3: The endpoint lists notes. | A hidden note. | Paging. | `GET /notes`, P-1 | S2 |", "")
                .replace("| — | `NoteStore.add`, P-2 | S1 |", "| — | — | S1 |")  # nothing meets AC-2
                .replace("- **Covers:** REQ-2, AC-3", "- **Covers:** AC-3")
                .replace("## 7. Out of scope", "## Out of scope"))  # fmt: skip
        problems, *_ = self.check(plan)
        expected = [
            "Section 7 (Out of scope) is missing",
            "S2: no Done when field.",
            "S2 (wave 1) depends on S1 (wave 1): not an earlier wave.",
            "Wave 1: S1, S2 all write `notes/store.py`",
            "S2: its row in the execution graph leaves out `packages/mcp/notes.py` of its Writes.",
            "S2: `hone:coder` / —; review: `money-reviewer` is no package's coder, skill and reviewer",
            "P-1: By is 'the team', not user or architect.",
            "P-1: no Rejected",
            "AC-2: no Met by in section 6",
            "AC-3: in plans/requirements.md, but not in section 6.",
            "REQ-2: no step's Covers names it.",
        ]
        for text in expected:
            self.assertTrue(any(text in p for p in problems), f"{text!r} not in {problems}")
        self.assertEqual(len(problems), len(expected), problems)

    def test_steps_and_graph_must_agree(self):
        plan = PLAN.replace("| S2 | 2 | S1 |", "| S2 | 2 | none |")
        plan = plan.replace("### S2: The notes endpoint", "### S3: The notes")
        problems, *_ = self.check(plan)
        self.assertIn("S3: not in the execution graph (section 3).", problems)
        self.assertIn("S2: in the execution graph, but section 4 has no `### S2:` step.", problems)
        self.assertIn("AC-3: section 6 names S2, which section 4 does not hold.", problems)

    def test_the_graph_names_every_file_of_a_steps_writes(self):
        writes = "- **Writes:** `notes/store.py`, `tests/test_store.py`, `notes/views/list.py`, notes/README.md"
        plan = PLAN.replace("- **Writes:** `notes/store.py`, `tests/test_store.py`", writes)
        row = "| S1 | 1 | none | `store.py`, `notes/views/`, notes/README.md, their tests |"
        problems, *_ = self.check(plan.replace("| S1 | 1 | none | `notes/store.py`, `tests/test_store.py` |", row))
        self.assertEqual(
            [p.split(". ")[0] for p in problems],
            ["S1: its row in the execution graph leaves out `tests/test_store.py` of its Writes"],
        )

        row = "| S1 | 1 | none | `notes/*`, `tests/test_*.py` |"
        problems, *_ = self.check(plan.replace("| S1 | 1 | none | `notes/store.py`, `tests/test_store.py` |", row))
        self.assertEqual(problems, [])

    def test_lists_counts_and_line_numbers_to_look_at(self):
        do = "- **Do:** serve the three notes (3) after line 40 of `a.py:12`."
        plan = PLAN.replace("- **Do:** serve the notes.", do)
        _, look_at, *_ = self.check(plan)
        [line] = [entry for entry in look_at if "serve" in entry]
        self.assertIn("three, (3), line 40, .py:12", line)

    def test_lists_the_phrases_that_build_on_existing_code(self):
        do = (
            "- **Do:** serve the notes, built like `notes/store.py`: private helpers `_read` and `_write`; any other"
            " error is rethrown, as `NoteStore.add` does.\n- **Tests:** a client fixture, as the `reader` fixture of"
            " `tests/test_store.py` does; the same load and abort sequence as `useNotes`; a copy of the guard."
        )
        problems, _, builds_on, _ = self.check(PLAN.replace("- **Do:** serve the notes.", do))
        self.assertEqual(problems, [])
        self.assertEqual([entry.split(":")[0] for entry in builds_on], ["S2 Do"] * 2 + ["S2 Tests"] * 3)
        self.assertIn("built like `notes/store.py`: private helpers", builds_on[0])
        self.assertIn("as `NoteStore.add` does", builds_on[1])
        self.assertIn("as the `reader` fixture of `tests/test_store.py` does", builds_on[2])
        self.assertIn("the same load and abort sequence as `useNotes`", builds_on[3])
        self.assertIn("a copy of the guard", builds_on[4])

    def test_a_phrase_that_names_no_code_is_not_listed(self):
        do = "- **Do:** serve the notes like the existing tests, as a user does, the same way."
        _, _, builds_on, _ = self.check(PLAN.replace("- **Do:** serve the notes.", do))
        self.assertEqual(builds_on, [])

    def test_without_requirements_section_6_is_the_source(self):
        (self.root / "plans" / "requirements.md").unlink()
        problems, *_ = self.check(PLAN.replace("- **Covers:** REQ-2, AC-3", "- **Covers:** AC-3"))
        self.assertEqual(problems, [])

    def test_a_rule_left_to_an_existing_test_is_listed(self):
        for tests in (
            "a move: the existing tests of the store cover it.",
            "`tests/test_store.py` proves the order and does not change.",
            "`tests/test_store.py` passes unchanged. They pin every line.",
            "none: it runs the existing ones.",
        ):
            with self.subTest(tests):
                plan = PLAN.replace("- **Do:** serve the notes.", f"- **Do:** serve the notes.\n- **Tests:** {tests}")
                problems, _, _, left = self.check(plan)
                self.assertEqual((problems, left), ([], [f"S2: {tests}"]))

    def test_a_new_test_and_a_step_that_covers_no_rule_are_not_listed(self):
        for tests, covers in (
            ("a hidden note is left out (catches a missing filter); the existing notes stay.", ["REQ-2"]),
            ("none: a document.", ["C-1"]),
        ):
            with self.subTest(tests):
                self.assertEqual(plancheck.left_to_tests(tests, covers), [])


class CheckPlanCommandTest(TempHomeCase):
    def test_exits_1_on_a_problem(self):
        repo = self.make_repo()
        (repo / "plans").mkdir()
        (repo / "plans" / "implementation-plan.md").write_text(PLAN.replace("## 5. Stop", "## Stop"), encoding="utf-8")
        result = self.hone("check-plan", cwd=repo)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("- Section 5 (Stop conditions) is missing", result.stdout)

    def test_prints_the_phrases_that_build_on_existing_code_and_exits_0(self):
        repo = self.make_repo()
        (repo / "plans").mkdir()
        plan = PLAN.replace("- **Do:** serve the notes.", "- **Do:** serve the notes, as `NoteStore.add` does.")
        (repo / "plans" / "implementation-plan.md").write_text(plan, encoding="utf-8")
        result = self.hone("check-plan", cwd=repo)
        self.assertIn("1 phrases that build on existing code", result.stdout)
        self.assertIn("Builds on existing code: for each, the step calls the function it names", result.stdout)
        self.assertIn("- S2 Do: serve the notes, as `NoteStore.add` does.", result.stdout)
        self.assertNotIn("Left to existing tests", result.stdout)

    def test_prints_the_rules_left_to_existing_tests_and_exits_0(self):
        repo = self.make_repo()
        (repo / "plans").mkdir()
        plan = PLAN.replace("- **Do:** serve the notes.", "- **Do:** serve the notes.\n- **Tests:** none; as before.")
        (repo / "plans" / "implementation-plan.md").write_text(plan, encoding="utf-8")
        result = self.hone("check-plan", cwd=repo)
        self.assertIn("1 rules left to existing tests,", result.stdout)
        self.assertIn("Left to existing tests: for each rule the step covers, read the test", result.stdout)
        self.assertIn("- S2: none; as before.", result.stdout)
        self.assertNotIn("Ignored by git", result.stdout)

    def ignored(self, writes, rules="logs\n", name="shop"):
        """What check-plan prints about a plan whose step S2 writes WRITES, with RULES in packages/mcp/.gitignore."""
        repo = self.make_repo(name)
        (repo / "packages" / "mcp" / "logs").mkdir(parents=True)
        (repo / "packages" / "mcp" / "logs" / "old.py").write_text("", encoding="utf-8")
        git("add", "-A", cwd=repo)
        (repo / "packages" / "mcp" / ".gitignore").write_text(rules, encoding="utf-8")
        (repo / ".git" / "info").mkdir(exist_ok=True)
        (repo / ".git" / "info" / "exclude").write_text("/plans/\n", encoding="utf-8")
        (repo / "plans").mkdir()
        plan = PLAN.replace("`packages/mcp/notes.py`", writes)
        (repo / "plans" / "implementation-plan.md").write_text(plan, encoding="utf-8")
        return self.hone("check-plan", cwd=repo).stdout

    def test_lists_a_new_file_that_git_ignores(self):
        out = self.ignored("`packages/mcp/notes.py`, `packages/mcp/logs/new.py`, `packages/mcp/logs/old.py`")
        self.assertIn(" 1 files that git ignores.", out)
        self.assertIn("Ignored by git: the step's tests pass with these files, and its commit leaves them out.", out)
        rule = "is ignored by `logs` (packages/mcp/.gitignore, line 1)."
        self.assertIn(f"- S2: `packages/mcp/logs/new.py`: it {rule}", out)

    def test_asks_about_a_new_file_in_a_folder(self):
        for name, folder in (("slash", "packages/mcp/logs/"), ("star", "packages/mcp/logs/*")):
            with self.subTest(folder):
                out = self.ignored(f"`{folder}`", name=name)
                self.assertIn(f"- S2: `{folder}`: a new file in it is ignored by `logs`", out)

    def test_an_ignored_file_is_no_line_when_a_step_changes_the_ignore_file(self):
        out = self.ignored("`packages/mcp/logs/new.py`, `packages/mcp/.gitignore`")
        self.assertIn(" 0 files that git ignores.", out)

    def test_a_file_that_a_later_rule_takes_back_is_not_ignored(self):
        out = self.ignored("`packages/mcp/logs/new.py`", "logs/*\n!logs/new.py\n")
        self.assertIn(" 0 files that git ignores.", out)

    def test_plans_and_paths_outside_the_repository_are_no_lines(self):
        out = self.ignored("`plans/report.md`, `../other/logs/x.py`, `packages/mcp/logs/new.py`")
        self.assertIn(" 1 files that git ignores.", out)


if __name__ == "__main__":
    unittest.main()
