"""The tables of plans/progress.md, checked against the format the development skill gives them."""

import re
import unittest

from hone import progress
from support import ROOT

RIGHT = """\
# Progress

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|------|------|--------|------------|--------------|------------|-------|
| S1 | 1 | done | 1 | 0 | AM-1 | `a || b` became `a ?? b`; a \\| in text |
| **S2** | 1 | **done** (with S1's fix) | 0 | 0 | | |
| S3 | 2 | pending | | | |

## Amendments

| ID | Steps | Replaces | With | Intent | Still catches | Code change |
|----|-------|----------|------|--------|---------------|-------------|
| AM-1.1 | S1 | S1 Writes | adds `x.py` | export | the store | none |

## Cleanup

| ID | Package | Found in | File | Change | Status |
|----|---------|----------|------|--------|--------|
| CL-1 | engine | S1 review 1 | store.py | `if a || b:` becomes `if a:` | open |
| CL-2 | engine | S2 review 1 | store.py | a typo | fixed: in S2's fix round |

## Found

| ID | Package | Found in | File | Problem | Status |
|----|---------|----------|------|---------|--------|
| F-1 | api | S2 review 1 | notes.py | a stale name | left |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
"""


def with_row(after, row):
    """RIGHT with ROW added after the row that starts with AFTER."""
    line = next(line for line in RIGHT.splitlines(keepends=True) if line.startswith(after))
    return RIGHT.replace(line, line + row + "\n")


class ProblemsTest(unittest.TestCase):
    def test_right_tables_have_none(self):
        self.assertEqual(progress.problems(RIGHT), [])

    def test_the_skill_names_the_statuses_the_format_has(self):
        skill = (ROOT / "skills" / "development" / "SKILL.md").read_text(encoding="utf-8")
        statuses = re.search(r"A step is (.*?) \(section 4\)", skill, re.DOTALL).group(1)
        self.assertEqual(re.findall(r"`(\w+)`", statuses), list(progress.STEP_STATUS))

    def test_a_row_with_a_cell_too_many(self):
        text = with_row("| CL-2 |", "| CL-3 | engine | S3 review 1 | a.py | `x` | y | open |")
        [problem] = progress.problems(text)
        self.assertEqual(
            problem,
            "line 21 (CL-3): 7 cells, its header has 6. Keep every note in the last cell, and write a | outside code"
            " as \\|.",
        )

    def test_a_row_too_short_to_have_a_status(self):
        text = with_row("| CL-2 |", "| CL-3 | engine | a.py | a typo | open |")
        self.assertEqual(progress.problems(text), ["line 21 (CL-3): 5 cells, its header has 6: no Status."])

    def test_an_item_in_another_table_than_its_own(self):
        text = with_row("| F-1 |", "| CL-3 | engine | S3 review 1 | a.py | a typo | open |")
        self.assertEqual(
            progress.problems(text), ["line 27: CL-3 is in Found, whose rows are F-<n>; move it to Cleanup."]
        )
        text = with_row("| CL-2 |", "| X-1 | engine | S3 review 1 | a.py | a typo | open |")
        self.assertEqual(progress.problems(text), ["line 21: X-1 is in Cleanup, whose rows are CL-<n>."])

    def test_a_status_the_format_does_not_have(self):
        text = with_row("| S3 |", "| S4 | 2 | waiting | | | | |")
        text = text.replace("| a typo | fixed: in S2's fix round |", "| a typo | done |")
        self.assertEqual(
            progress.problems(text),
            [
                "line 8 (S4): status is none of pending, coding, review, arbitration, done, blocked, left.",
                "line 21 (CL-2): status is none of open, fixed, left.",
            ],
        )

    def test_a_step_with_two_rows(self):
        text = with_row("| S3 |", "| S1 | 2 | done | | | | again |")
        self.assertEqual(progress.problems(text), ["lines 5, 8: S1 has 2 rows; keep one per step."])

    def test_rows_cut_off_from_their_table(self):
        text = RIGHT.replace(
            "|------|--------|------------|\n",
            "|------|--------|------------|\n| S1 | review 3 after 2 fix rounds | resolved: one more round |\n\n"
            "| S3 | review 3 after 2 fix rounds | resolved: left |\n",
        )
        [problem] = progress.problems(text)
        self.assertEqual(
            problem,
            "line 34 (S3): rows without their table's header and separator line above them. Join them to their"
            " table: no blank line or text between the rows of one table.",
        )

    def test_a_stop_without_an_answer_once_its_step_runs_again(self):
        stop = "|------|--------|------------|\n"
        for resolution in ("", "open: needs your decision", "waiting for the user"):
            text = RIGHT.replace(stop, stop + f"| S3 | review 3 after 2 fix rounds | {resolution} |\n")
            [problem] = progress.problems(text)
            self.assertEqual(
                problem,
                "line 32 (S3): the stop has no answer in Resolution, but S3 is pending. Record the user's"
                " answer: `ANSWER: S3 | <the answer>` (Stop, step 2).",
            )
        blocked = RIGHT.replace("| S3 | 2 | pending", "| S3 | 2 | blocked")
        self.assertEqual(progress.problems(blocked.replace(stop, stop + "| S3 | review 3 | open |\n")), [])
        answered = stop + "| S3 | review 3 | user: one more fix round |\n"
        self.assertEqual(progress.problems(RIGHT.replace(stop, answered)), [])

    def test_finds_the_steps_table_under_a_heading_too(self):
        text = RIGHT.replace("# Progress\n", "# Progress\n\n## Steps\n").replace(
            "| S3 | 2 | pending", "| S3 | 2 | later"
        )
        self.assertEqual(
            progress.problems(text),
            ["line 9 (S3): status is none of pending, coding, review, arbitration, done, blocked, left."],
        )

    def test_an_extra_step_whose_wave_names_no_round(self):
        for wave in ("X", "", "R"):
            [problem] = progress.problems(with_row("| S3 ", f"| X1 | {wave} | coding | | | | |"))
            self.assertEqual(
                problem,
                "line 8 (X1): the Wave of an extra step is `R<n>`, its round of found items, or `user`, a change the"
                " user asked for (Finish, step 7).",
            )
        for wave in ("R1", "`R2`", "user"):
            self.assertEqual(progress.problems(with_row("| S3 ", f"| X1 | {wave} | coding | | | | |")), [])
        # A step of the plan may be called X1 too: it has a wave of the plan.
        self.assertEqual(progress.problems(with_row("| S3 ", "| X1 | 2 | coding | | | | |"), {"X1": "2"}), [])


def report(kind, step, text, **more):
    head = {"VERDICT": text.split()[1]} if kind == "review" else {"STATUS": "DONE"}
    return {"kind": kind, "step": step, "report": text, "head": head, **more}


class CleanupTest(unittest.TestCase):
    def fixed(self, *events):
        return sorted(progress.fixed_cleanup(events))

    def test_lists_the_open_items_of_one_table(self):
        self.assertEqual(progress.open_items(RIGHT, "Cleanup"), ["CL-1"])
        self.assertEqual(progress.open_items(RIGHT, "Found"), [])
        self.assertEqual(progress.open_items("no tables", "Cleanup"), [])

    def test_an_item_is_fixed_once_the_review_of_its_step_approves(self):
        fix = report(
            "fix", "S1", "STATUS: DONE\nCLEANUP:\n- **CL-1**: fixed. CL-2 fixed (a note)\nDONE WHEN: CL-9: fixed\n"
        )
        self.assertEqual(self.fixed(fix), [])
        self.assertEqual(self.fixed(fix, report("review", "S2", "VERDICT: APPROVED\n")), [])
        self.assertEqual(self.fixed(fix, report("review", "S1", "VERDICT: CHANGES_REQUESTED\n")), [])
        self.assertEqual(self.fixed(report("review", "S1", "VERDICT: APPROVED\n"), fix), [])
        self.assertEqual(self.fixed(fix, report("review", "S1", "VERDICT: APPROVED\n")), ["CL-1", "CL-2"])

    def test_a_fix_counts_through_a_later_round_of_its_step(self):
        first = report("implement", "S1", "STATUS: DONE\nCLEANUP: CL-1: fixed\n")
        again = report("fix", "S1", "STATUS: DONE\nCLEANUP: none\n")
        reviews = [report("review", "S1", f"VERDICT: {verdict}\n") for verdict in ("CHANGES_REQUESTED", "APPROVED")]
        self.assertEqual(self.fixed(first, reviews[0], again, reviews[1]), ["CL-1"])

    def test_an_item_not_fixed_or_taken_back_is_not_fixed(self):
        approval = report("review", "S1", "VERDICT: APPROVED\n")
        fixed = report("fix", "S1", "STATUS: DONE\nCLEANUP: CL-1: fixed\n")
        refused = report("fix", "S1", "STATUS: DONE\nCLEANUP: CL-1: not fixed: outside the package. CL-2, unclear\n")
        self.assertEqual(self.fixed(refused, approval), [])
        self.assertEqual(self.fixed(fixed, refused, approval), [])
        self.assertEqual(self.fixed(fixed, approval, refused, approval), [])


class FoundAtFinishTest(unittest.TestCase):
    FINISHED = RIGHT.replace("| S3 | 2 | pending | | | |", "| S3 | 2 | done | | | |")

    def close(self, *found, extra=(), text=FINISHED):
        rows = "".join(f"| F-{n} | api | S3 | api.py | {problem} | {status} |\n" for n, problem, status in found)
        text = text.replace("| F-1 | api | S2 review 1 | notes.py | a stale name | left |\n", rows)
        steps = "".join(f"| X{n} | {wave} | {status} | | | | |\n" for n, wave, status in extra)
        return progress.found_at_finish(text.replace("| S3 | 2 | done | | | |\n", "| S3 | 2 | done | | | |\n" + steps))

    def test_sorts_the_open_items_once_every_step_is_done(self):
        found = (
            (1, "Tidy: an older copy", "open"),
            (2, "Defect: a lost error", "open"),
            (3, "**Tidy:** a stale comment", "open"),
            (4, "a race, with no label", "open"),
            (5, "Defect: a flaky test", "fixed"),
            (6, "Tidy: dead code", "left: tidy"),
            (7, "Defect: two limits", "left: no document says which is right"),
        )
        self.assertEqual(self.close(*found), (["F-1", "F-3"], ["F-2", "F-4"], 1, ["F-7"]))

    def test_names_none_while_a_step_or_an_extra_step_is_not_done(self):
        item = (1, "Defect: a lost error", "open")
        unfinished = self.FINISHED.replace("| **S2** | 1 | **done**", "| **S2** | 1 | review")
        self.assertNotEqual(unfinished, self.FINISHED)
        self.assertEqual(self.close(item, text=unfinished), ([], [], 0, []))
        self.assertEqual(self.close(item, extra=[(1, "R1", "review")]), ([], [], 0, []))

    def test_a_step_the_user_left_does_not_keep_the_finish_waiting(self):
        item = (1, "Defect: a lost error", "open")
        for status in ("left", "left: not worth it"):
            self.assertEqual(self.close(item, extra=[(1, "R1", status)]), ([], ["F-1"], 2, []))

    def test_counts_the_rounds_of_extra_steps(self):
        item = (1, "Defect: a lost error", "open")
        for extra, number in (
            ([(1, "R1", "done"), (2, "R1", "done")], 2),
            ([(1, "R1", "done"), (2, "R3", "done"), (3, "R2", "done")], 4),
            ([(1, "user", "done")], 1),
        ):
            self.assertEqual(self.close(item, extra=extra), ([], ["F-1"], number, []))

    def test_names_none_without_a_steps_table(self):
        self.assertEqual(
            progress.found_at_finish(
                "## Found\n\n| ID | Problem | Status |\n|---|---|---|\n| F-1 | Defect: a lost error | open |\n"
            ),
            ([], [], 0, []),
        )


class FoundLinesTest(unittest.TestCase):
    TABLE = "## Found\n\n| ID | Package | Found in | File | Problem | Status |\n|---|---|---|---|---|---|\n"

    def lines(self, *rows):
        return progress.found_lines(self.TABLE + "".join(f"| {row} |\n" for row in rows))

    def test_lists_the_fixed_items_then_the_left_ones_with_their_reasons_then_the_tidying(self):
        self.assertEqual(
            self.lines(
                "F-1 | api | S1 | a.py | Tidy: an older copy. Predates the run. | left: tidy",
                "F-2 | api | S1 | b.py | Defect: LOW. Two limits differ. Which is right? | left: the limit stays 50.",
                "**F-3** | api | S1 | c.py | **Defect:** MEDIUM. An error in `d.py` is lost. Fix: raise it. | fixed (X1)",
                "F-4 | api | S1 | e.py | **Tidy:** a stale comment | left: tidy",
                "F-5 | api | S1 | f.py | a race, with no label | left",
            ),
            [
                "Problems found outside the task, all closed:",
                "- fixed: F-3, c.py: An error in `d.py` is lost.",
                "- left: F-2, b.py: Two limits differ. Left because: the limit stays 50.",
                "- left: F-5, f.py: a race, with no label",
                "- left, only tidying: F-1, a.py; F-4, e.py",
            ],
        )

    def test_an_item_still_open_is_named_and_the_list_not_called_closed(self):
        self.assertEqual(
            self.lines(
                "F-1 | api | S1 | a.py | Defect: a lost error | open", "F-2 | api | S1 | b.py | Tidy: x | fixed"
            ),
            ["Problems found outside the task:", "- fixed: F-2, b.py: x", "- open: F-1, a.py: a lost error"],
        )

    def test_gives_the_first_of_several_files_and_counts_the_others(self):
        files = "`src/a.py` (`load`, line 3), `src/b.py`, src/a.py and `tests/c.py`"
        self.assertEqual(
            self.lines(f"F-1 | api | S1 | {files} | Defect: a lost error | fixed")[1:],
            ["- fixed: F-1, src/a.py and 2 more: a lost error"],
        )

    def test_an_abbreviation_ends_no_sentence(self):
        for first in (
            "The text is wrong for a rejected feed (e.g. `FEED=premium` with a valid key)",
            "One form is lost, i.e. `MaxRetryError`",
            "E.g. A blank key passes",
            "It stops, e.g. on a blank key",
        ):
            line = self.lines(f"F-1 | api | S1 | a.py | Defect: LOW. {first}. Fix: raise it. | fixed")[1]
            self.assertEqual(line, f"- fixed: F-1, a.py: {first}.")
        self.assertEqual(
            self.lines("F-1 | api | S1 | a.py | Wrong type. `load` hides it. | fixed")[1],
            "- fixed: F-1, a.py: Wrong type.",
        )

    def test_a_word_of_the_problem_is_no_label(self):
        for problem in (
            "Low limits are ignored",
            "High-level code reads it: twice",
            "tidy up, or not",
            "the limit is low, so it stops",
        ):
            line = self.lines(f"F-1 | api | S1 | a.py | {problem} | fixed")[1]
            self.assertEqual(line, f"- fixed: F-1, a.py: {problem}")

    def test_nothing_without_items_and_a_row_cut_short_is_skipped(self):
        self.assertEqual(progress.found_lines("# Progress\n"), [])
        self.assertEqual(self.lines(), [])
        self.assertEqual(self.lines("F-1 | api"), [])


if __name__ == "__main__":
    unittest.main()
