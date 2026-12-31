"""`hone progress` (lib/hone/record.py) and the hook that sets a step's status when its sub-agent is launched."""

import json
import os
import subprocess
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone

from hone import archive, config, errlog, plandoc, progress, record
from support import ROOT, TempHomeCase, posix_only, refusal, run_hook

PLAN = """# Implementation Plan: limit the discount

- Type: feature

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | none | a.py | `hone:coder` / —; review: `hone:code-reviewer` |
| S2 | 2 | S1 | b.py | `hone:coder` / —; review: `hone:code-reviewer` |
| X1 | 2 | S1 | README.md | `hone:coder` / —; review: `hone:code-reviewer` |
| EV | 3 | S2 | none | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: limit
"""
REPLY = """DECISION: AMEND

Both places are wrong.

---

**AMENDMENT (AM-7.1):** S1, Do: "`a → b`" → "`grep "x|y"` finds | nothing"
STEPS: S1 and S2 (EV is not affected)
INTENT: the old
  text's aim
STILL CATCHES: a missing `None | int`

- AMENDMENT: section 1, P-3, Decision: "x" → "y"
STEPS: P-3 only
INTENT: the same
STILL CATCHES: as above
CODE CHANGE: a.py: drop `LIMIT`
LIMIT = 3
"""


class ProgressCase(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo("shop")
        self.plans = self.repo / "plans"
        self.plans.mkdir()
        (self.plans / "implementation-plan.md").write_text(PLAN, encoding="utf-8")

    def progress(self, *entries, stdin=None):
        return self.hone("progress", *entries, cwd=self.repo, stdin=stdin)

    def record(self, *entries, stdin=None):
        result = self.progress(*entries, stdin=stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        statuses = config.gate_statuses(self.repo)
        self.assertEqual(progress.problems(self.text(), progress.planned_steps(self.plans), statuses), [])
        return result.stdout

    def refused(self, reason, *entries, stdin=None):
        before = self.text() if (self.plans / "progress.md").exists() else None
        result = self.progress(*entries, stdin=stdin)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr)
        self.assertEqual(self.text() if before is not None else None, before)

    def text(self):
        return (self.plans / "progress.md").read_text(encoding="utf-8")

    def rows(self, title):
        table = record.Table(self.text().splitlines(), title)
        return {cells[0]: dict(zip(table.header, cells)) for _, cells in table.rows()}

    def step(self, name):
        return self.rows("Steps")[name]

    def log(self, **event):
        with open(self.plans / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")

    def report(self, kind, step="S1", **head):
        sha = archive.plan_sha(self.plans)
        self.log(kind=kind, step=step, head=head, report="", agent_id=os.urandom(4).hex(), plan_sha=sha)


class ProgressCommandTest(ProgressCase):
    def test_the_first_entry_creates_the_file_from_the_plan(self):
        self.assertEqual(self.record("S1=coding"), "S1 coding\n")
        self.assertTrue(self.text().startswith("# Progress: limit the discount\n"))
        rows = self.rows("Steps")
        self.assertEqual([(k, r["wave"], r["status"]) for k, r in rows.items()],
                         [("S1", "1", "coding"), ("S2", "2", "pending"), ("X1", "2", "pending"), ("EV", "3", "pending")])  # fmt: skip
        self.assertEqual([len(self.rows(name)) for name in record.TABLES], [0, 0, 0, 0])

    def test_a_plan_without_a_graph_gives_the_steps_of_its_headings(self):
        plan = "# Plan\n\n### Decisions\n\n### S1: a\n\n### S2: b\n"
        (self.plans / "implementation-plan.md").write_text(plan, encoding="utf-8")
        self.record("S2=done")
        self.assertEqual([(k, r["wave"]) for k, r in self.rows("Steps").items()], [("S1", "1"), ("S2", "2")])

    def test_records_what_a_report_brings_in_one_call(self):
        said = self.record(
            "S1=done",
            "-",
            stdin="NOTE: S1 | a | b and `c | d`, it`s\nCLEANUP: S1 | shop | a.py | Tests: no case\n  for `x | y` or p|q\n"
            "FOUND: S1 | shop | b.py | Defect: a race\nFOUND: S1 | shop | c.py | Tidy: a name\nF-2=left: tidy\n",
        )
        self.assertEqual(said.splitlines()[0], "S1 done; S1 noted; CL-1 open; F-1 open; F-2 open; F-2 left")
        self.assertEqual(self.step("S1")["notes"], "a \\| b and `c | d`, it\\`s")
        self.assertEqual(self.rows("Cleanup")["CL-1"]["change"], "Tests: no case for `x | y` or p\\|q")
        self.assertEqual(self.rows("Found")["F-2"]["status"], "left: tidy")
        self.record("S1,S2=review", "CL-1=fixed", "-", stdin="NOTE: S1 | more\nAGAIN: F-1 | S2\nAGAIN: F-1 | S2\n")
        self.assertEqual(self.step("S1")["notes"], "a \\| b and `c | d`, it\\`s; more")
        self.assertEqual((self.step("S1")["status"], self.step("S2")["status"]), ("review", "review"))
        self.assertEqual(self.rows("Found")["F-1"]["found in"], "S1, S2")
        self.assertEqual(self.rows("Cleanup")["CL-1"]["status"], "fixed")

    def test_takes_several_statuses_written_as_one_word(self):
        items = "".join(f"CLEANUP: S1 | shop | a.py | Tests: {n}\n" for n in range(4))
        self.record("-", stdin=items + "FOUND: S1 | shop | b.py | Tidy: a name\n")
        said = self.record("CL-1=fixed,CL-2,CL-3=fixed;F-1=left: a name, no more,CL-4=fixed,S1=coding")
        self.assertEqual(said, "CL-1 fixed; CL-2 fixed; CL-3 fixed; F-1 left; CL-4 fixed; S1 coding\n")
        self.assertEqual([row["status"] for row in self.rows("Cleanup").values()], ["fixed"] * 4)
        self.assertEqual(self.rows("Found")["F-1"]["status"], "left: a name, no more")
        self.refused("CL-1=fixed CL-2=fixed: an item is `open`", "CL-1=fixed CL-2=fixed")
        self.refused("CL-9: no such item", "CL-1=open,CL-9=open")

    def test_a_note_on_an_item_goes_into_its_text(self):
        self.record(
            "-",
            stdin="CLEANUP: S1 | shop | a.py | Name: rename x\nFOUND: S1 | shop | b.py | Defect: LOW. It fails. Fix: y\n"
            "NOTE: F-1 | arbiter FIX: one rule | for all\nNOTE: CL-1 | after S2\nSTEP: X2 | R1 | F-1\n",
        )
        found, cleanup = self.rows("Found")["F-1"], self.rows("Cleanup")["CL-1"]
        self.assertEqual(found["problem"], "Defect: LOW. It fails. Fix: y. Note: arbiter FIX: one rule \\| for all")
        self.assertEqual((cleanup["change"], cleanup["status"]), ("Name: rename x. Note: after S2", "open"))
        self.assertEqual(self.step("X2")["notes"], "F-1")
        self.refused("F-9: no such item in the Found table", "-", stdin="NOTE: F-9 | text\n")

    def test_says_when_a_step_is_done_without_a_review(self):
        self.record("S1,S2=coding")
        self.assertIn("launch the review", self.record("S1=done"))
        self.record("S2=review")
        self.assertEqual(self.record("S2=done"), "S2 done\n")

    def test_reminds_of_an_approved_step_that_is_still_in_review(self):
        reminder = "S1 is approved and is still `review`. Stage it and record `S1=done` (2.5).\n"
        self.record("S1,S2=review")
        self.report("implement")
        self.report("review", VERDICT="CHANGES_REQUESTED")
        self.assertNotIn("still `review`", self.record("-", stdin="NOTE: S1 | a\n"))
        self.report("fix")
        self.report("review", VERDICT="APPROVED")
        self.assertEqual(self.record("-", stdin="NOTE: S1 | b\n"), "S1 noted\n" + reminder)
        self.assertIn(reminder, self.progress().stdout)
        self.assertEqual(self.record("S1=done"), "S1 done\n")
        self.assertNotIn("still `review`", self.progress().stdout)

    def test_help_lists_the_entries(self):
        self.assertIn("CLEANUP: <step> | <package>", self.progress("--help").stdout)

    def test_counts_fix_rounds_and_arbitrations(self):
        self.record("S1=fix")
        self.record("S1=review")
        self.assertIn("S1 coding (fix round 2)", self.record("S1=fix"))
        self.record("S1=arbitration")
        self.record("S1=arbitration")  # the hook on the launch and the orchestrator may both say it
        self.record("S1=coding")
        self.assertIn("(arbitration 2)", self.record("S1=arbitration"))
        self.assertEqual((self.step("S1")["fix rounds"], self.step("S1")["arbitrations"]), ("2", "2"))

    def test_a_stop_and_its_answer(self):
        self.record("-", stdin="STOP: S1 | the bench fails | twice\n")
        self.assertEqual(self.step("S1")["status"], "blocked")
        self.assertIn("ANSWER: S1 |", self.progress("S1=coding").stdout)
        self.record("-", stdin="ANSWER: S1 | run it again\n")
        self.assertEqual(self.rows("Stops")["S1"]["resolution"], "run it again")
        self.refused("no stop that waits", "-", stdin="ANSWER: S1 | twice\n")

    def test_new_steps(self):
        self.record(
            "X2=coding",
            "-",
            stdin="NOTE: X2 | F-1\nSTEP: X2 | R1 |\nSTEP: N1 | after S1 | RP-1\n"
            "STOP: S1 | RP-1 waits for the user's OK\nANSWER: S1 | yes\n",
        )
        self.assertEqual([self.step(s)["status"] for s in ("X2", "N1")], ["coding", "pending"])
        self.assertEqual((self.step("N1")["wave"], self.step("X2")["notes"]), ("after S1", "F-1"))
        self.refused("is in the Steps table already", "-", stdin="STEP: S1 | 3 |\n")
        self.refused("the wave of the extra step X3", "-", stdin="STEP: X3 | 4 |\n")

    def test_a_step_the_arbiter_added_waits_for_the_users_yes(self):
        self.record("-", stdin="STOP: S1 | ESCALATE: which percent?\nANSWER: S1 | option 1\n")
        new = "STEP: N1 | after S1 | RP-1: the data\n"
        self.refused("once the user has accepted RP-1", "S1=pending", "-", stdin=new)
        self.progress("-", stdin="STOP: S1 | RP-1 waits for the user's OK\n")
        self.refused("once the user has accepted RP-1", "-", stdin=new)  # asked, not answered
        self.record("S1=pending", "-", stdin=new + "ANSWER: S1 | yes, run them\n")
        self.assertEqual((self.step("N1")["status"], self.step("S1")["status"]), ("pending", "pending"))
        self.record("-", stdin="STEP: N2 | after N1 | RP-1\n")
        self.refused("accepted RP-2", "-", stdin="STEP: N3 | after N1 | RP-2\n")
        self.refused("name the RP-<n>", "-", stdin="STEP: N3 | after N1 | more work\n")

    def test_takes_an_amend_without_quotes(self):
        self.log(kind="arbitration", step="S1", report=REPLY, task_no=1, agent_id="b")
        self.assertEqual(self.record("AMEND:", "S1", "S2=review"), "AM-1 (2 rows): S1, S2; S2 review\n")

    def test_takes_a_reason_without_quotes(self):
        self.record("-", stdin="FOUND: S1 | shop | a.py | Tidy: x\nFOUND: S1 | shop | b.py | Tidy: y\n")
        said = self.record(
            "F-1=left:", "a", "private", "copy", "S1=done", "F-2=left:", "tidy", "-", stdin="NOTE: S1 | z\n"
        )
        self.assertEqual(said.splitlines()[0], "F-1 left; S1 done; F-2 left; S1 noted")
        self.assertEqual([row["status"] for row in self.rows("Found").values()], ["left: a private copy", "left: tidy"])
        self.refused("`left: <reason>`", "F-1=left:", "S1=review")
        self.refused("Not an entry", "S1=done", "approved")

    def test_copies_an_amendment_from_the_arbiters_reply(self):
        self.log(kind="arbitration", step="S1", report="DECISION: AMEND\n\nAMENDMENT: old", task_no=1, agent_id="a")
        self.log(kind="arbitration", step="S1", report=REPLY, task_no=1, agent_id="b")
        self.assertEqual(self.record("-", stdin="AMEND: S1\n"), "AM-1 (2 rows): S1, S2\n")
        rows = self.rows("Amendments")
        self.assertEqual(
            rows["AM-1.1"],
            {
                "id": "AM-1.1", "steps": "S1, S2", "replaces": 'S1, Do: "`a → b`"',
                "with": '"`grep "x|y"` finds \\| nothing"', "intent": "the old text's aim",
                "still catches": "a missing `None | int`",
                "code change": "a.py: drop `LIMIT` LIMIT = 3",  # the reply gives it once, for both places
            },
        )  # fmt: skip
        self.assertEqual((rows["AM-1.2"]["steps"], rows["AM-1.2"]["with"]), ("S1", '"y"'))
        self.assertEqual([self.step(s)["amendments"] for s in ("S1", "S2", "EV")], ["AM-1", "AM-1", ""])
        self.assertEqual(self.record("-", stdin=REPLY.replace("P-3 only", "EV")), "AM-2 (2 rows): S1, S2, EV\n")
        self.assertEqual(self.step("S2")["amendments"], "AM-1, AM-2")

    def test_an_amendment_it_cannot_read_whole_is_not_recorded(self):
        self.record("S1=coding")
        self.refused("holds no reply of the arbiter on S2", "-", stdin="AMEND: S2\n")
        self.log(kind="arbitration", step="S2", report=REPLY, report_truncated=True)
        self.refused("too long for the log", "-", stdin="AMEND: S2\n")
        self.refused("CODE CHANGE", "S1=done", "-", stdin="AMENDMENT: a → b\nSTEPS: S1\nINTENT: i\nSTILL CATCHES: s\n")

    def test_one_wrong_entry_records_nothing(self):
        self.record("S1=coding")
        for reason, entry in (
            ("S9: no such step", "S9=done"),
            ("a step is pending", "S1=finished"),
            ("CL-4: no such item", "CL-4=fixed"),
            ("takes 4 parts", "CLEANUP: S1 | shop | a.py"),
            ("takes 2 parts", "NOTE: S1"),
            ("Not an entry", "the step is done"),
        ):
            with self.subTest(entry):
                self.refused(reason, "S2=done", entry)
                self.refused(reason, "S2=done", "-", stdin=entry + "\n")
        # A wrong status after a text is no part of the text.
        self.refused("a step is pending", "-", stdin="NOTE: S1 | a note\nS1,S2=finished\n")
        self.record("-", stdin="FOUND: S1 | shop | a.py | Tidy: x\n")
        self.refused("`left: <reason>`", "F-1=left")

    def test_without_an_entry_it_shows_the_state_and_the_entries(self):
        self.assertIn("No step has started", self.progress().stdout)
        self.assertFalse((self.plans / "progress.md").exists())
        self.record(
            "S1=done", "-", stdin="FOUND: S1 | shop | a.py | Tidy: x\nCLEANUP: S1 | shop | a.py | y\nCL-1=fixed\n"
        )
        said = self.progress("-", stdin="").stdout
        self.assertTrue(
            said.startswith("S1 done; S2 pending; X1 pending; EV pending; F-1 open\n\nhone progress "), said
        )

    def test_names_the_packages_when_an_items_is_unknown(self):
        (self.repo / ".claude").mkdir()
        for package in ("api", "web"):
            (self.repo / package).mkdir()
        config = {"packages": [{"name": "api", "path": "api"}, {"name": "web", "path": "web"}]}
        (self.repo / ".claude" / "hone.json").write_text(json.dumps(config), encoding="utf-8")
        self.record("-", stdin="CLEANUP: S1 | api | README.md | a typo\nFOUND: S1 | none | docs/a.md | Tidy: x\n")
        self.refused("api, web", "-", stdin="CLEANUP: S1 | ap | README.md | a typo\n")

    def test_repairs_the_notes_of_a_row_edited_by_hand(self):
        self.record("S1=coding")
        text = self.text().replace(
            "| S1 | 1 | coding | 0 | 0 |  |  |", "| S1 | 1 | coding | 0 | 0 | | note; | engine |"
        )
        (self.plans / "progress.md").write_text(text, encoding="utf-8")
        self.record("S1=review")
        self.assertEqual((self.step("S1")["status"], self.step("S1")["notes"]), ("review", "note;; engine"))

    def test_prints_the_reminders_of_the_finish(self):
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "hone.json").write_text(
            '{"packages": [{"name": "shop", "path": "."}], "found_items": "fix"}', encoding="utf-8"
        )
        said = self.record("S1,S2,X1,EV=done", "-", stdin="FOUND: S1 | shop | a.py | Defect: x\n")
        self.assertIn("Round 1 of 3: fix as extra steps", said)

    def test_a_configuration_with_an_error_does_not_fail_what_is_recorded(self):
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "hone.json").write_text('{"packages": []}', encoding="utf-8")
        self.record("S1,S2,X1,EV=done", "-", stdin="FOUND: S1 | shop | a.py | Defect: x\n")

    @posix_only
    def test_does_not_wait_for_a_stdin_that_stays_open(self):
        # The Bash tool may leave the command's stdin open, with nothing in it.
        command = ["sh", (ROOT / "bin" / "hone").as_posix(), "progress", "S1=done"]
        with subprocess.Popen(command, cwd=self.repo, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            try:
                process.wait(timeout=20)
            finally:
                process.kill()
        self.assertEqual(self.step("S1")["status"], "done")
        self.record("S2=done", stdin="NOTE: S2 | a heredoc without its `-`\n")
        self.assertIn("heredoc", self.step("S2")["notes"])

    def test_writers_wait_for_each_other(self):
        self.record("S1=coding")
        threads = [
            threading.Thread(target=record.update, args=(self.plans, lambda lines: slow_note(lines)))
            for _ in range(8)
        ]  # fmt: skip
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(self.step("S1")["notes"], "; ".join(["x"] * 8))
        self.assertEqual([p.name for p in self.plans.glob(".progress*")], [])

    def test_a_lock_left_by_a_writer_that_died_does_not_hold_the_run(self):
        lock = self.plans / ".progress.lock"
        lock.write_text("", encoding="utf-8")
        old = time.time() - 60
        os.utime(lock, (old, old))
        self.record("S1=done")


def slow_note(lines):
    time.sleep(0.01)
    return record.note(lines, "S1", "x")


class CellTest(unittest.TestCase):
    def test_any_text_is_one_cell(self):
        for text in (
            "a | b",
            "`a | b` | c",
            "it`s | x",
            "``a ` | b`` |",
            "ends in \\",
            "a \\| b",
            "x\n\ny | z",
            "\\\\",
            "`",
        ):
            with self.subTest(text):
                self.assertEqual(len(plandoc.cells(record.row([record.cell(text), "`x`", "end"]))), 3)


MESSAGES = {
    "coding": "Implement step S1 of plans/implementation-plan.md.\nRun `hone brief implement S1` and follow it.",
    "review": "Review step S1 of plans/implementation-plan.md.\nRun `hone brief review S1`",
    "arbitration": "Step S1 of plans/implementation-plan.md reports a plan defect.\nSource: the coder",
}


FIX = "Step S1 of plans/implementation-plan.md: these changes are requested:\n- x"


class LaunchHookTest(ProgressCase):
    def launch(self, message, key="prompt", agent=None, **more):
        payload = {
            "tool_name": "Agent",
            "tool_input": {key: message, "subagent_type": agent},
            "cwd": str(self.repo),
            **more,
        }
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}
        result = run_hook("mark_launch.py", payload, env=env)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual(errlog.read(), [])
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"] if result.stdout else ""

    def test_the_launch_of_a_sub_agent_sets_the_status(self):
        for status, message in MESSAGES.items():  # the first one creates the file
            self.assertEqual(self.launch(message), "")
            self.assertEqual(self.step("S1")["status"], status)
        self.assertEqual(self.launch(FIX, key="message"), "")
        self.assertEqual((self.step("S1")["status"], self.step("S1")["arbitrations"]), ("coding", "1"))

    def reviewed(self, verdict="CHANGES_REQUESTED", kind="review", step="S1"):
        """STEP after a coder's report and a review, or a gate of the project, with VERDICT."""
        self.report("fix", step)
        self.launch(MESSAGES["review"].replace("S1", step))
        self.report(kind, step, VERDICT=verdict)

    def test_counts_the_fix_round_a_review_asked_for(self):
        for number, said in (
            (1, "round 1 of 3 for step S1."),
            (2, "round 2 of 3"),
            (3, "last one"),
            (4, "past the limit"),
        ):
            self.reviewed()
            self.assertIn(said, self.launch(FIX, key="message" if number % 2 else "prompt"))
            self.assertEqual((self.step("S1")["status"], self.step("S1")["fix rounds"]), ("coding", str(number)))
        self.assertEqual(self.step("S2")["fix rounds"], "0")

    def test_counts_a_round_once_whoever_records_it(self):
        self.reviewed()
        self.launch(FIX, key="message")
        self.assertEqual(self.record("S1=fix"), "S1 coding (fix round 1, counted already)\n")
        self.assertEqual(self.launch(FIX), "")  # SendMessage failed: a new coder gets the message
        self.reviewed()
        self.assertEqual(self.record("S1=fix"), "S1 coding (fix round 2)\n")
        self.assertEqual(self.launch(FIX, key="message"), "")
        self.assertEqual(self.step("S1")["fix rounds"], "2")

    def test_counts_no_round_that_no_review_asked_for(self):
        self.reviewed("APPROVED")  # a cleanup round
        self.assertEqual(self.launch(FIX, key="message"), "")
        self.reviewed()  # its defect was the plan's: the arbiter amended it
        self.report("arbitration", DECISION="AMEND")
        self.assertEqual(self.launch(FIX, key="message"), "")
        self.assertEqual(self.step("S1")["fix rounds"], "0")
        self.report("fix", STATUS="DONE")  # with a failing command, which the orchestrator counts
        self.assertEqual(self.record("S1=fix"), "S1 coding (fix round 1)\n")
        self.assertEqual(self.record("S1=fix"), "S1 coding (fix round 2)\n")

    def test_counts_the_round_a_gate_asked_for(self):
        self.reviewed(kind="qa")
        self.assertIn("round 1 of 3", self.launch(FIX, key="message"))

    def test_a_launch_before_the_steps_entry_makes_its_row(self):
        self.launch(MESSAGES["coding"].replace("S1", "X2") + "\nDo: fix F-1.")
        self.assertEqual((self.step("X2")["wave"], self.step("X2")["status"]), ("", "coding"))
        self.record("-", stdin="STEP: X2 | R1 | F-1\n")
        self.assertEqual((self.step("X2")["wave"], self.step("X2")["status"]), ("R1", "coding"))

    def test_leaves_a_step_the_user_left(self):
        self.record("S1=left")
        self.launch("Step S1 of plans/implementation-plan.md: these changes are requested:\nUndo", key="message")
        self.assertEqual(self.step("S1")["status"], "left")

    def test_a_launch_in_other_words_counts_by_its_agent(self):
        self.record("-", stdin="STEP: X2 | R1 | F-1\n")
        for step, status, agent, message in (
            (
                "X2",
                "arbitration",
                "hone:plan-arbiter",
                "Extra step X2 (its text is in plans/progress.md) reports a plan",
            ),
            ("X2", "review", "hone:code-reviewer", "Final review of step X2 of plans/progress.md. Step S1 is done."),
            ("S1", "coding", "hone:coder", "Step S1 of plans/implementation-plan.md is reopened. Apply AM-5.1."),
        ):
            self.launch(message, agent=agent)
            self.assertEqual(self.step(step)["status"], status)
        before = self.text()
        self.launch("Look at step S2", agent="Explore")  # no agent of the run
        self.launch("Implement what step SHEET says", agent="hone:coder")  # no step of the run
        self.launch("Please send your report on step S2 again.", key="message")  # a question to a running agent
        self.assertEqual(self.text(), before)

    def test_other_messages_change_nothing(self):
        self.launch("Look for the tests of the discount")
        self.launch("Decide the found items F-1 of plans/progress.md.\nF-1 | step S1")
        self.launch(MESSAGES["coding"], agent_id="a1")  # a sub-agent's own launch
        self.assertFalse((self.plans / "progress.md").exists())
        (self.plans / "implementation-plan.md").unlink()
        self.launch(MESSAGES["coding"])
        self.assertFalse((self.plans / "progress.md").exists())

    def test_runs_before_every_launch(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
        [entry] = [h for h in hooks if "mark_launch.py" in h["hooks"][0]["command"]]
        self.assertEqual(entry["matcher"], "Agent|Task|SendMessage")

    def test_refuses_a_launch_sent_twice(self):
        def at(seconds):
            return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")

        def started(message, seconds, **result):
            result = {"status": "async_launched", "agentId": "a1b2", "prompt": message, **result}
            return {"type": "user", "timestamp": at(seconds), "toolUseResult": result}

        coder, arbiter = MESSAGES["coding"], MESSAGES["arbitration"]
        items = "Decide the found items F-1 of plans/progress.md."
        other = "Step S1 is reopened."  # by its agent
        stopped = {"type": "queue-operation", "content": "<task-notification> <task-id>a1b2</task-id>"}
        failed = {"type": "user", "timestamp": at(3), "toolUseResult": "Error: no verdict for Agent"}
        later = {"type": "assistant", "timestamp": at(1), "message": {"content": [{"type": "text", "text": "x"}]}}
        session = self.repo / "session.jsonl"
        for name, records, message, refused in (
            ("a coder", [started(coder, 3), later], coder, True),
            (
                "an arbiter, after another agent's launch",
                [started(arbiter, 6), started(coder, 2, agentId="c3d4")],
                arbiter,
                True,
            ),
            ("found items", [started(items, 3)], items, True),
            ("in other words", [started(other, 3)], other, True),
            ("another message", [started(coder, 3)], arbiter, False),
            ("the first one failed", [failed, later], coder, False),
            ("the first one was stopped", [started(coder, 9), stopped], coder, False),
            ("long ago", [started(coder, 90)], coder, False),
            ("a session without records", [], coder, False),
        ):
            with self.subTest(name):
                self.record("S1=pending")
                lines = "".join(json.dumps(rec) + "\n" for rec in records)
                session.write_text('{"cut\n' + lines, encoding="utf-8")
                before = self.text()
                tool_input = {"prompt": message, "subagent_type": "hone:coder"}
                payload = {"tool_input": tool_input, "cwd": str(self.repo), "transcript_path": str(session)}
                env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}
                result = run_hook("mark_launch.py", payload, env=env)
                self.assertEqual((result.returncode, result.stderr), (0, ""))
                self.assertEqual("(a1b2) is still at work" in (refusal(result) or ""), refused)
                if refused:
                    self.assertTrue(refusal(result).startswith("Nothing is broken. "))
                    self.assertEqual(self.text(), before)
        self.assertEqual(errlog.read(), [])

    def test_refuses_an_extra_step_without_its_text(self):
        first = "Implement step X2 of plans/implementation-plan.md."
        command = "\nRun `hone brief implement X2 --package shop` and follow the brief it prints."
        wrapped = command + " If the command fails, reply\nBLOCKED with its output."
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)}

        def answer(message):
            payload = {"tool_input": {"prompt": message, "subagent_type": "hone:coder"}, "cwd": str(self.repo)}
            result = run_hook("mark_launch.py", payload, env=env)
            self.assertEqual((result.returncode, result.stderr, errlog.read()), (0, "", []))
            return refusal(result)

        self.record("-", stdin="STEP: X2 | R1 | fix F-1\n")
        for message in (first, first + command, first + wrapped, first + wrapped.replace("reply\n", "reply ")):
            with self.subTest(message):
                said = answer(message)
                self.assertTrue(said.startswith("Nothing is broken. hone did not launch X2"), said)
                self.assertIn("Do, Writes and Done when", said)
                self.assertEqual(self.step("X2")["status"], "pending")
        for message in (
            first + wrapped + "\n\nDo: fix F-1.",
            first + "\nDo: fix F-1." + wrapped,
            first + command + "\nDo: name the check with its output.",
            first[:-1] + ": fix F-1." + wrapped,
            (first + wrapped).replace("X2", "X1"),  # the plan holds a step of this name
        ):
            with self.subTest(message):
                self.assertIsNone(answer(message))
        self.log(kind="implement", step="X2", step_text="Do: fix F-1.", agent_id="a1", report="", head={})
        self.assertIsNone(answer(first + wrapped))  # its brief has the text from the first launch

    def test_a_message_to_a_running_agent_is_never_refused(self):
        message = "Step S1 of plans/implementation-plan.md: these changes are requested:\n- x"
        session = self.repo / "session.jsonl"
        result = {"status": "async_launched", "agentId": "a1b2", "prompt": message}
        now = datetime.now(timezone.utc).isoformat()
        session.write_text(json.dumps({"timestamp": now, "toolUseResult": result}) + "\n", encoding="utf-8")
        self.launch(message, key="message", transcript_path=str(session))
        self.assertEqual(self.step("S1")["status"], "coding")

    def test_a_broken_table_is_left_to_the_next_check(self):
        (self.plans / "progress.md").write_text("# Progress\n", encoding="utf-8")
        self.launch(MESSAGES["coding"])
        self.assertEqual(self.text(), "# Progress\n")


if __name__ == "__main__":
    unittest.main()
