"""Which steps wait while a question to the user is open (lib/hone/stops.py), as `hone progress` says it and as the
launch hook holds it."""

import json
import os
import unittest

from hone import errlog, progress, stops
from support import TempHomeCase, refusal, run_hook

CONFIG = {
    "packages": [
        {"name": "engine", "path": "packages/engine"},
        {"name": "api", "path": "packages/api"},
        {"name": "site", "path": "packages/site"},
    ]
}
AGENT = "`hone:coder` / —; review: `hone:code-reviewer`"
PLAN = f"""# Implementation Plan: discounts

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-1 | One rounding. | REQ-1 | user | Simple. | — |

## 2. Contract

### 2.1 Discounts

`apply_discount(total, percent) -> Decimal`

### 2.2 Labels

`label_text(name: str) -> str`

| ID | Text |
|----|------|
| T-1 | `Sale ends today` |

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| E1 | 1 | none | `packages/engine/discount.py` | {AGENT} |
| E2 | 2 | none | `packages/engine/label.py` | {AGENT} |
| A1 | 2 | E1 | `packages/api/discount.py` | {AGENT} |
| A2 | 3 | A1 | `packages/api/total.py` | {AGENT} |
| W1 | 1 | none | `packages/site/label.py` | {AGENT} |
| W2 | 2 | W1 | `packages/site/price.py` | {AGENT} |
| W3 | 3 | W1 | `packages/site/footer.py` | {AGENT} |
| W4 | 4 | W1 | `packages/site/banner.py` | {AGENT} |

## 4. Steps

### E1: Discounts

- **Do:** write 2.1, for REQ-1.

### E2: Labels

- **Do:** write 2.2.

### A1: Serve the discount

- **Do:** serve it.

### A2: Serve the total

- **Do:** serve it.

### W1: Labels on the site

- **Covers:** REQ-2 to REQ-4
- **Do:** show 2.2 with `str`.

### W2: Prices on the site

- **Do:** call `apply_discount` and show the price.

### W3: The footer

- **Do:** a line of text, P-1, 12.1 px high.

### W4: The banner

- **Do:** show T-1.
"""
REQUIREMENTS = "# Requirements\n\n- REQ-1: discounts\n- REQ-3: labels\n"
OTHERS = ["E2", "A1", "A2", "W1", "W2", "W3", "W4"]


class StopsCase(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo("shop")
        for package in CONFIG["packages"]:
            (self.repo / package["path"]).mkdir(parents=True)
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "hone.json").write_text(json.dumps(CONFIG), encoding="utf-8")
        self.plans = self.repo / "plans"
        self.plans.mkdir()
        (self.plans / "implementation-plan.md").write_text(PLAN, encoding="utf-8")
        (self.plans / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")

    def progress(self, *entries, stdin=None):
        return self.hone("progress", *entries, cwd=self.repo, stdin=stdin)

    def record(self, *entries, stdin=None):
        result = self.progress(*entries, stdin=stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def stop(self, touches=None, step="E1", reason="which rounding?"):
        end = f" | touches: {touches}" if touches else ""
        return self.record("-", stdin=f"STOP: {step} | {reason}{end}\n")

    def launch(self, step, message="Implement step {} of plans/implementation-plan.md."):
        payload = {
            "tool_name": "Agent",
            "tool_input": {"prompt": message.format(step), "subagent_type": "hone:coder"},
            "cwd": str(self.repo),
        }
        result = run_hook("mark_launch.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual(errlog.read(), [])
        return result


class WhoWaitsTest(StopsCase):
    def run_of(self, touches, step="E1"):
        self.stop(touches, step)
        lines = (self.plans / "progress.md").read_text(encoding="utf-8").splitlines()
        return stops.Run(self.plans, lines, CONFIG["packages"])

    def why(self, touches, step="E1", steps=OTHERS):
        run = self.run_of(touches, step)
        return {one: why for one in steps if (why := run.why_waits(one))}

    def test_a_question_about_the_step_alone_holds_its_package_and_what_builds_on_it(self):
        self.assertEqual(
            self.why("only this step"),
            {"E2": "same package as E1", "A1": "depends on E1", "A2": "depends on E1"},
        )

    def test_a_stop_that_does_not_say_what_it_touches_holds_every_step(self):
        self.assertEqual(self.why(None), dict.fromkeys(OTHERS, "the stop of E1 does not say what it touches"))

    def test_a_contract_item_holds_the_steps_that_cite_it_or_name_its_code(self):
        why = self.why("contract 2.1")
        self.assertEqual({step: why.get(step) for step in ("W1", "W2", "W3", "W4")}, {
            "W1": None, "W2": "names `apply_discount`, as 2.1 does", "W3": None, "W4": None,
        })  # fmt: skip

    def test_an_id_of_the_contract_holds_the_step_that_cites_it(self):
        why = self.why("T-1")
        self.assertEqual({step: why.get(step) for step in ("W1", "W3", "W4")},
                         {"W1": None, "W3": None, "W4": "uses T-1"})  # fmt: skip

    def test_a_citation_counts_the_items_above_and_below_and_the_ranges(self):
        self.assertEqual(self.why("2.2", steps=["W1"]), {"W1": "uses 2.2"})
        self.assertEqual(stops.contract_items("2.1 to 2.3, 12.1, $2.5, 2.50%, v2.7.x, 2.4.1."),
                         ["2.1", "2.3", "2.4.1", "2.2"])  # fmt: skip

    def test_a_part_of_an_item_holds_the_step_that_cites_the_whole(self):
        plan = PLAN.replace("| ID | Text |", "#### 2.2.1 Texts\n\n| ID | Text |")
        (self.plans / "implementation-plan.md").write_text(plan, encoding="utf-8")
        self.assertEqual(self.why("2.2.1", steps=["W1", "W3"]), {"W1": "uses 2.2.1"})

    def test_an_item_without_a_heading_holds_the_steps_that_might_use_it(self):
        plan = PLAN.replace("### 2.1 Discounts", "Discounts (2.1):")
        (self.plans / "implementation-plan.md").write_text(plan, encoding="utf-8")
        self.assertEqual(self.why("2.1", steps=["W3"]), {"W3": "section 2 has no heading 2.1 to compare it with"})

    def test_requirements_and_decisions_by_their_ids_and_ranges(self):
        self.assertEqual(self.why("REQ-3, P-1", steps=["W1", "W2", "W3"]), {"W1": "uses REQ-3", "W3": "uses P-1"})

    def test_a_done_step_holds_its_package_and_what_builds_on_it(self):
        self.record("W1=done")
        self.assertEqual(self.why("step W1", steps=["W2", "W3"]), {"W2": "depends on W1", "W3": "depends on W1"})

    def test_a_touched_step_that_others_do_not_build_on_holds_its_package(self):
        self.record("W3=done")
        why = self.why("W3", step="E2", steps=["A2", "W1", "W2"])
        self.assertEqual(why, {"W1": "same package as W3", "W2": "same package as W3"})

    def test_a_touched_step_that_has_not_started_waits_alone(self):
        self.assertEqual(self.why("W3", step="E2", steps=["W1", "W2", "W3"]), {"W3": "the question touches it"})

    def test_a_file_holds_the_step_that_writes_it(self):
        text = PLAN.replace("a line of text", "a line of text beside `packages/site/price.py`")
        (self.plans / "implementation-plan.md").write_text(text, encoding="utf-8")
        self.assertEqual(
            self.why("`packages/site/price.py`", steps=["W2", "W3"]), {"W2": "writes packages/site/price.py"}
        )

    def test_two_questions_hold_what_either_holds(self):
        self.stop("only this step", step="W1")
        self.assertEqual(set(self.why("only this step")), set(OTHERS) - {"W1"})

    def test_without_the_packages_every_step_waits(self):
        self.stop("only this step")
        lines = (self.plans / "progress.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(stops.Run(self.plans, lines, None).why_waits("W1"), "the package of E1 is not known")

    def test_a_step_the_arbiter_added_is_judged_by_its_own_row(self):
        graph = PLAN[PLAN.index("| Step | Wave") : PLAN.index("| E1 | 1")]
        added = f"# RP-1\n\n{graph}| N1 | 3 | A1 | `packages/site/new.py` | {AGENT} |\n\n### N1: New\n\n- **Do:** x\n"
        (self.plans / "added-steps.md").write_text(added, encoding="utf-8")
        self.assertEqual(self.why("only this step", steps=["N1"]), {"N1": "depends on E1"})


class CommandTest(StopsCase):
    def test_says_who_waits_and_who_goes_on(self):
        out = self.stop("only this step")
        self.assertIn("Waits for the user: E1.\n", out)
        self.assertIn("Do not start before the answer: E2 (same package as E1); A1, A2 (depends on E1).\n", out)
        self.assertIn("The run goes on with: W1, W2, W3, W4.\nStart now: W1.\n", out)
        reason = next(line for line in self.text().splitlines() if "which rounding?" in line)
        self.assertIn("which rounding? [touches: only this step]", reason)

    def text(self):
        return (self.plans / "progress.md").read_text(encoding="utf-8")

    def test_a_broken_environment_and_new_steps_hold_every_step(self):
        for report, head, why in (
            ("STATUS: BLOCKED\nno such command", {"STATUS": "BLOCKED"}, "E1's last report is BLOCKED"),
            ("BLOCKED: `hone brief` failed", {}, "E1's last report is BLOCKED"),
            ("DECISION: REPLAN\n", {"DECISION": "REPLAN"}, "the arbiter plans new steps"),
        ):
            with self.subTest(report):
                events = [
                    {"kind": "implement", "step": "E1", "report": report, "head": head},
                    {"kind": "implement", "step": "W1", "report": "STATUS: DONE", "head": {"STATUS": "DONE"}},
                ]
                (self.plans / "events.jsonl").write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
                out = self.stop("only this step")
                self.assertIn(f"({why}, so every other step waits too)", out)
                self.assertNotIn("The run goes on", out)
                self.record("E1=pending", "-", stdin="ANSWER: E1 | go on\n")

    def test_starts_one_step_of_a_package_at_a_time(self):
        self.record("W1=done")
        self.assertIn("Start now: W2.\n", self.stop("only this step"))
        self.launch("W2")
        out = self.record("NOTE: W2 | runs")
        self.assertNotIn("Start now", out)
        self.assertNotIn("Nothing runs", out)

    def test_says_when_the_dialog_may_open(self):
        self.record("W1,W2,W3,W4=done")
        said = (
            "Nothing runs and nothing may start: open the dialog with the question now, unless a card already asks it."
        )
        self.assertIn(said, self.stop("only this step"))
        self.assertIn(said, self.progress().stdout)  # a new session asks for the state

    def test_says_nothing_of_it_once_the_user_has_answered(self):
        self.stop("only this step")
        out = self.record("E1=pending", "-", stdin="ANSWER: E1 | round half up\n")
        self.assertNotIn("Waits for the user", out)
        self.assertEqual(progress.problems(self.text()), [])

    def test_a_stopped_step_that_works_again_holds_nobody(self):
        self.stop("only this step")
        self.assertNotIn("Waits for the user", self.record("E1=coding"))

    def test_refuses_what_the_plan_does_not_name(self):
        result = self.progress("-", stdin="STOP: E1 | why? | touches: 2.9, REQ-1\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("STOP: 2.9 is in neither the plan nor the requirements.", result.stderr)

    def test_a_reason_that_speaks_of_what_it_touches_names_nothing(self):
        out = self.stop(reason="ESCALATE. What it touches: 2.1 only. Options: a | b")
        self.assertIn("(the stop of E1 does not say what it touches)", out)

    def test_none_does_not_mean_the_step_alone(self):
        for said in ("none", "`none`", "nothing known", "unclear", "-"):
            with self.subTest(said):
                self.assertNotIn("The run goes on", self.stop(said))
                self.record("E1=pending", "-", stdin="ANSWER: E1 | go on\n")


class LaunchTest(StopsCase):
    def test_refuses_the_coder_of_a_step_that_waits(self):
        self.stop("only this step")
        result = self.launch("A1")
        said = "Nothing is broken. hone did not launch A1: it waits for the user's answer about E1 (depends on E1)."
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertTrue(refusal(result).startswith(said), refusal(result))
        self.assertNotRegex((self.plans / "progress.md").read_text(encoding="utf-8"), r"\| A1 \|[^\n]*coding")

    def test_lets_the_others_and_the_stopped_step_start(self):
        self.stop("only this step")
        self.assertIsNone(refusal(self.launch("W1")))
        self.assertIsNone(refusal(self.launch("E1")))  # the user's answer may restart it

    def test_lets_a_step_that_runs_already_go_on(self):
        self.record("A1=coding")
        self.stop()
        self.assertIsNone(refusal(self.launch("A1")))
        fix = "Step {} of plans/implementation-plan.md: these changes are requested:\n- x"
        self.assertIsNone(refusal(self.launch("A1", fix)))

    def test_lets_every_step_start_after_the_answer(self):
        self.stop()
        self.record("-", stdin="ANSWER: E1 | round half up\n")
        self.assertIsNone(refusal(self.launch("A1")))


if __name__ == "__main__":
    unittest.main()
