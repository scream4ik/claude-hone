"""How hone reads plans, progress files and sub-agent reports into the metrics of `hone summary`."""

import json
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401  (puts lib/ on the path)
from hone import archive, metrics, summary


class ReportParsingTest(unittest.TestCase):
    def test_counts_numbered_items_and_reads_none_as_zero(self):
        report = (
            "VERDICT: CHANGES_REQUESTED\nBLOCKING:\n1. a bug\n2. lost coverage\nCLEANUP: none\n"
            "NON_BLOCKING: none. I checked every file against the plan.\n"
        )
        self.assertEqual(metrics.section_items(report, "BLOCKING"), 2)
        self.assertEqual(metrics.section_items(report, "CLEANUP"), 0)
        self.assertEqual(metrics.section_items(report, "NON_BLOCKING"), 0)

    def test_found_and_checked_count_apart_from_cleanup(self):
        report = (
            "VERDICT: APPROVED\nBLOCKING: none\nCLEANUP:\n1. a stale docstring\nFOUND:\n1. a bug in a file the run "
            "did not change\n2. a case the plan leaves out\nNON_BLOCKING: none\nCHECKED: each case has a test.\n"
        )
        self.assertEqual(metrics.section_items(report, "CLEANUP"), 1)
        self.assertEqual(metrics.section_items(report, "FOUND"), 2)
        self.assertEqual(metrics.section_items(report, "NON_BLOCKING"), 0)

    def test_prose_after_none_is_not_a_finding(self):
        report = "BLOCKING: none\nI checked the migration and the tests.\nCLEANUP: none\n"
        self.assertEqual(metrics.section_items(report, "BLOCKING"), 0)

    def test_none_of_is_a_finding(self):
        self.assertEqual(metrics.section_items("BLOCKING: None of the new tests can fail.\n", "BLOCKING"), 1)

    def test_a_missing_field_counts_nothing(self):
        self.assertEqual(metrics.section_items("VERDICT: APPROVED\n", "BLOCKING"), 0)

    def test_step_ids_from_cells_with_titles_and_markup(self):
        for cell, key in (
            ("S01 Storage: add", "S01"),
            ("**E1**", "E1"),
            ("S4b", "S4b"),
            ("EV", "EV"),
            ("", "?"),
            (None, "?"),
        ):
            self.assertEqual(metrics.step_key(cell), key, cell)

    def test_the_coder_of_a_step(self):
        self.assertEqual(summary.coder_of("`hone:coder` / api; review: `money-reviewer`"), "hone:coder")
        self.assertEqual(summary.coder_of("web-coder"), "web-coder")
        self.assertEqual(summary.coder_of(""), "?")

    def test_card_counts_and_token_amounts(self):
        self.assertEqual((metrics.counted(1, "step"), metrics.counted(0, "step")), ("1 step", "0 steps"))
        self.assertEqual((metrics.tokens(61_400), metrics.tokens(1_940_000)), ("61k", "1.9M"))


class PlanFilesTest(unittest.TestCase):
    def setUp(self):
        self.plans = Path(tempfile.mkdtemp())

    def plan(self, text):
        (self.plans / "implementation-plan.md").write_text(text, encoding="utf-8")

    def test_task_type_from_the_plan_header(self):
        for header, task_type in (
            ("- Type: feature", "feature"),
            ("- Type: `fix` (corrects wrong behaviour)", "fix"),
            ("- Type: rewrite", ""),
            ("- Packages: api", ""),
        ):
            self.plan(f"# Implementation Plan: x\n\n{header}\n")
            self.assertEqual(archive.plan_type(self.plans), task_type, header)

    def test_finds_a_table_by_its_columns(self):
        markdown = (
            "| Step | Status |\n|---|---|\n| S1 | done |\n\ntext\n\n| ID | Replaces |\n|:--|--:|\n| AM-1.1 | S1 Do |\n"
        )
        self.assertEqual(metrics.table_with(markdown, "ID", "Replaces"), [{"ID": "AM-1.1", "Replaces": "S1 Do"}])
        self.assertEqual(metrics.table_with(markdown, "Step", "Reason"), [])
        piped = "| Step | Status | Notes |\n|---|---|---|\n| S1 | done | `a || b` kept |\n"
        self.assertEqual(
            metrics.table_with(piped, "Step"), [{"Step": "S1", "Status": "done", "Notes": "`a || b` kept"}]
        )

    def test_reads_events_and_skips_broken_lines(self):
        log = self.plans / "events.jsonl"
        log.write_text('{"kind": "review"}\nnot json\n\n', encoding="utf-8")
        self.assertEqual(archive.read_events(log), [{"kind": "review"}])
        self.assertEqual(archive.read_events(self.plans / "missing.jsonl"), [])


def usage(model, seconds, output):
    return {"model": model, "seconds": seconds, "input_tokens": 100, "cache_read_tokens": 1000, "output_tokens": output}


class MeasureRunTest(unittest.TestCase):
    """One run of two steps: S1 had a plan defect, an amendment, a blocking finding and a fix round; S2 an escalation
    and a stop."""

    def setUp(self):
        self.plans = Path(tempfile.mkdtemp())
        (self.plans / "implementation-plan.md").write_text(
            "# Implementation Plan: demo\n\n- Type: feature\n\n"
            "| Step | Agent / skill |\n|------|---------------|\n"
            "| S1 | `hone:coder` / api; review: `money-reviewer` |\n"
            "| S2 | `web-coder` / web; review: `hone:code-reviewer` |\n",
            encoding="utf-8",
        )
        (self.plans / "progress.md").write_text(
            "| Step | Status | Fix rounds | Arbitrations | Amendments |\n|---|---|---|---|---|\n"
            "| S1 | done | 1 | 1 | AM-1 |\n| S2 | done | 0 | 0 | |\n\n"
            "| ID | Replaces | Text |\n|---|---|---|\n| AM-1.1 | S1 Do | x |\n| AM-1.2 | S1 Tests | y |\n\n"
            "| Step | Reason |\n|---|---|\n| S2 | the provider's credentials are missing |\n",
            encoding="utf-8",
        )
        events = [
            {
                "kind": "implement",
                "step": "S1",
                "agent_type": "hone:coder",
                "head": {"STATUS": "PLAN_DEFECT"},
                # Logged before waits were kept apart: its 900 s call waited for an approval, and is no agent time.
                "usage": usage("claude-sonnet-5-5", 910, 50),
                "tools": {
                    "calls": {"Bash": 10, "Read": 2},
                    "failed": {"exit code": 2},
                    "polls": 1,
                    "repeated": [{"command": "pytest -q", "times": 3}],
                    "slow": [{"command": "sed -n 1,9p a.py", "seconds": 900}],
                    "result_chars": {"Bash": 900, "Read": 300},
                    "reads": [{"file": "plans/implementation-plan.md", "times": 2, "chars": 300}],
                },
            },
            {
                "kind": "arbitration",
                "step": "S1",
                "head": {"DECISION": "AMEND"},
                "usage": usage("claude-opus-5-5", 20, 80),
            },
            {
                "kind": "implement",
                "step": "S1",
                "agent_type": "hone:coder",
                "head": {},
                "report": "The tests are running in the background.",
                "usage": usage("claude-sonnet-5-5", 5, 0),
            },
            {"kind": "implement", "step": "S1", "agent_type": "hone:coder", "head": {"STATUS": "DONE"}},
            {
                "kind": "review",
                "step": "S1",
                "agent_type": "money-reviewer",
                "head": {"VERDICT": "CHANGES_REQUESTED"},
                "report": "VERDICT: CHANGES_REQUESTED\nBLOCKING:\n1. wrong rounding\nCLEANUP:\n1. stale comment\n2. typo\n",
            },
            {
                "kind": "fix",
                "step": "S1",
                "agent_type": "hone:coder",
                "head": {"STATUS": "DONE"},
                "tools": {
                    "calls": {"Bash": 4},
                    "failed": {"exit code": 1, "blocked": 1},
                    "polls": 2,
                    "repeated": [],
                    "slow": [{"command": "pytest -q", "seconds": 75}],
                    "result_chars": {"Bash": 100},
                    "reads": [],
                },
            },
            {
                "kind": "review",
                "step": "S1",
                "head": {"VERDICT": "APPROVED"},
                "report": "VERDICT: APPROVED\nBLOCKING: none\n",
            },
            {
                "kind": "implement",
                "step": "S2",
                "agent_type": "web-coder",
                "head": {"STATUS": "DONE"},
                "tools": {"calls": {"Bash": 3}, "failed": {}, "polls": 0, "repeated": [], "slow": []},
            },
            {
                "kind": "review",
                "step": "S2",
                "head": {"VERDICT": "APPROVED"},
                "report": "VERDICT: APPROVED\nBLOCKING: none. Checked every file.\nCLEANUP: none\n",
            },
            {"kind": "arbitration", "step": "S2", "head": {"DECISION": "ESCALATE"}},
            # The user chose an option that needs new steps: the arbiter plans them.
            {"kind": "arbitration", "step": "S2", "head": {"DECISION": "REPLAN"}},
        ]
        self.run_data = metrics.measure_run(self.plans, events)

    def test_totals(self):
        totals = self.run_data["totals"]
        expected = {
            "steps": 2,
            "fix_rounds": 1,
            "reviews": 3,
            "blocking": 1,
            "cleanup_found": 2,
            "plan_defects": 1,
            "arbitrations": 1,
            "escalations": 1,
            "replans": 1,
            "amendments": 1,
            "stops": 1,
            "seconds": 35,
            "input_tokens": 300,
            "cache_read_tokens": 3000,
            "output_tokens": 130,
        }
        self.assertEqual({key: totals[key] for key in expected}, expected)
        self.assertEqual((self.run_data["events_logged"], self.run_data["events_with_usage"]), (11, 3))

    def test_each_step_knows_its_coder_and_models(self):
        steps = self.run_data["steps"]
        self.assertEqual(steps["S1"]["agent"], "hone:coder")
        self.assertEqual(steps["S2"]["agent"], "web-coder")
        self.assertEqual(sorted(steps["S1"]["models"]), ["claude-opus-5-5", "claude-sonnet-5-5"])

    def test_each_agent_knows_its_models(self):
        # The arbiter's event carries no agent_type: its kind names it.
        self.assertEqual(
            self.run_data["agent_models"], {"hone:coder": ["claude-sonnet-5-5"], "arbitration": ["claude-opus-5-5"]}
        )

    def test_a_waiting_note_is_not_a_plan_defect(self):
        self.assertEqual(self.run_data["steps"]["S1"]["plan_defects"], 1)

    def test_sums_tool_calls_by_agent_and_marks_commands_with_their_step(self):
        self.assertEqual(
            self.run_data["tools"],
            {
                "hone:coder": {
                    "agents": 2,
                    "calls": 16,
                    "failed": {"exit code": 3, "blocked": 1},
                    "polls": 3,
                    "repeated": [{"command": "pytest -q", "times": 3, "step": "S1"}],
                    "slow": [{"command": "pytest -q", "seconds": 75, "step": "S1"}],
                    "waits": [{"command": "sed -n 1,9p a.py", "seconds": 900, "step": "S1"}],
                    "result_chars": {"Bash": 1000, "Read": 300},
                    "reads": [{"file": "plans/implementation-plan.md", "times": 2, "chars": 300, "step": "S1"}],
                },
                # An event logged before the hook counted results has none, and adds nothing.
                "web-coder": {
                    "agents": 1,
                    "calls": 3,
                    "failed": {},
                    "polls": 0,
                    "repeated": [],
                    "slow": [],
                    "waits": [],
                    "result_chars": {},
                    "reads": [],
                },
            },
        )

    def test_the_result_is_json(self):
        json.dumps(self.run_data)

    def test_a_step_id_with_a_hyphen_is_one_step(self):
        cells = ("S01 Storage: add notes", "**E1**", "ENG-1", "ENG-10 (verification)", "X1a")
        self.assertEqual([metrics.step_key(c) for c in cells], ["S01", "E1", "ENG-1", "ENG-10", "X1a"])


class ResumedAgentTest(unittest.TestCase):
    """A coder that waited for its background tests stopped three times; each stop logged its whole transcript so
    far, and the last one is a copy of its report."""

    def setUp(self):
        self.plans = Path(tempfile.mkdtemp())
        (self.plans / "implementation-plan.md").write_text("# Implementation Plan: demo\n", encoding="utf-8")
        tools = lambda calls: {"calls": {"Bash": calls}, "failed": {}, "polls": 0, "repeated": [], "slow": []}
        self.events = [
            {"agent_id": "c1", "kind": "implement", "step": "S1", "agent_type": "hone:coder", "head": {},
             "report": "Waiting for the tests.", "usage": usage("claude-sonnet-5-5", 10, 5), "tools": tools(2)},
            {"agent_id": "r0", "kind": "review", "step": "S0", "agent_type": "hone:code-reviewer",
             "head": {"VERDICT": "APPROVED"}, "report": "VERDICT: APPROVED\nBLOCKING: none\n"},
            {"agent_id": "c1", "kind": "implement", "step": "S1", "agent_type": "hone:coder",
             "head": {"STATUS": "DONE"}, "report": "STATUS: DONE\nDONE WHEN: tests: pass\n",
             "usage": usage("claude-sonnet-5-5", 30, 20), "tools": tools(6)},
            {"agent_id": "c1", "kind": "implement", "step": "S1", "agent_type": "hone:coder", "head": {},
             "report": "Done.", "usage": usage("claude-sonnet-5-5", 40, 25), "tools": tools(7)},
        ]  # fmt: skip

    def test_one_event_per_agent_with_its_report_and_its_last_cost(self):
        reports = metrics.agent_reports(self.events)
        self.assertEqual([ev["agent_id"] for ev in reports], ["r0", "c1"])
        coder = reports[1]
        self.assertEqual(coder["head"], {"STATUS": "DONE"})
        self.assertEqual(coder["report"], "STATUS: DONE\nDONE WHEN: tests: pass\n")
        self.assertEqual((coder["usage"]["seconds"], coder["tools"]["calls"]), (40, {"Bash": 7}))

    def test_a_resumed_agent_counts_once(self):
        run = metrics.measure_run(self.plans, self.events)
        self.assertEqual((run["totals"]["seconds"], run["totals"]["output_tokens"]), (40, 25))
        self.assertEqual((run["tools"]["hone:coder"]["agents"], run["tools"]["hone:coder"]["calls"]), (1, 7))
        self.assertEqual(run["events_logged"], 2)

    def test_a_coder_continued_for_a_fix_round_has_a_report_per_task(self):
        fix = {
            "agent_id": "c1",
            "task_no": 2,
            "kind": "fix",
            "step": "S1",
            "agent_type": "hone:coder",
            "head": {"STATUS": "DONE"},
            "report": "STATUS: DONE\n",
            "usage": usage("claude-sonnet-5-5", 5, 3),
        }
        events = [{**ev, "task_no": 1} if ev["agent_id"] == "c1" else ev for ev in self.events] + [fix]
        reports = metrics.agent_reports(events)
        self.assertEqual(
            [(ev["agent_id"], ev["kind"]) for ev in reports], [("r0", "review"), ("c1", "implement"), ("c1", "fix")]
        )
        self.assertEqual(reports[1]["head"], {"STATUS": "DONE"})

    def test_cost_by_task_tells_continued_fixes_and_second_reviews_apart(self):
        def ev(agent, task_no, kind, seconds):
            return {
                "agent_id": agent,
                "task_no": task_no,
                "kind": kind,
                "step": "S1",
                "head": {"STATUS": "DONE"},
                "report": "",
                "usage": {**usage("claude-sonnet-5-5", seconds, 10), "turns": 4},
            }

        events = [
            ev("c1", 1, "implement", 60),
            ev("r1", 1, "review", 30),
            ev("c1", 2, "fix", 20),
            ev("r2", 1, "review", 10),
            ev("c2", 1, "fix", 40),
        ]
        tasks = metrics.measure_run(self.plans, events)["tasks"]
        self.assertEqual(
            {task: (sums["tasks"], sums["seconds"]) for task, sums in tasks.items()},
            {
                "implement": (1, 60),
                "review": (1, 30),
                "fix, continued": (1, 20),
                "review, again": (1, 10),
                "fix": (1, 40),
            },
        )
        self.assertEqual((tasks["fix"]["turns"], tasks["fix"]["cache_read_tokens"]), (4, 1000))

    def test_events_without_an_agent_id_stand_alone(self):
        events = [{"kind": "review", "step": "S1", "head": {}}, {"kind": "review", "step": "S1", "head": {}}]
        self.assertEqual(len(metrics.agent_reports(events)), 2)


class MeasureSessionsTest(unittest.TestCase):
    def test_sums_sessions_by_kind_and_finds_the_sub_agents_no_event_logged(self):
        def cost(model, turns, max_context, output):
            return {
                "model": model,
                "turns": turns,
                "seconds": 60,
                "input_tokens": 100,
                "cache_read_tokens": 1000,
                "max_context": max_context,
                "output_tokens": output,
            }

        sessions = {
            # The architect's web search is no pipeline agent: no event logs it, and that is no defect.
            "s1": {
                "kind": "architect",
                "usage": cost("claude-opus-5-5", 10, 300, 50),
                "phases": {
                    "exploring": cost("claude-opus-5-5", 7, 200, 30),
                    "writing and checking": cost("claude-opus-5-5", 3, 300, 20),
                },
                "subagents": {"a9": {"bytes": 10, "usage": cost("claude-haiku-5-5", 2, 50, 3)}},
            },
            "s2": {
                "kind": "development",
                "usage": cost("claude-haiku-5-5", 40, 900, 20),
                "subagents": {
                    "a1": {"bytes": 10, "usage": cost("claude-sonnet-5-5", 5, 100, 7)},
                    "a2": {"bytes": 10, "usage": cost("claude-opus-5-5", 3, 200, 9)},
                },
            },
            "s3": {"kind": "development", "usage": cost("claude-haiku-5-5", 2, 400, 1), "subagents": {}},
        }
        measured = metrics.measure_sessions(sessions, [{"agent_id": "a1"}])
        development = measured["kinds"]["development"]
        self.assertEqual(
            {key: development[key] for key in ("sessions", "turns", "max_context", "output_tokens", "models")},
            {"sessions": 2, "turns": 42, "max_context": 900, "output_tokens": 21, "models": ["claude-haiku-5-5"]},
        )
        self.assertEqual((measured["subagents"]["sessions"], measured["subagents"]["output_tokens"]), (3, 19))
        self.assertEqual((measured["unlogged"]["sessions"], measured["unlogged"]["models"]), (1, ["claude-opus-5-5"]))
        self.assertEqual(
            {part: sums["turns"] for part, sums in measured["phases"].items()},
            {"architect: exploring": 7, "architect: writing and checking": 3},
        )

    def test_reads_a_missing_or_broken_sessions_file_as_none(self):
        folder = Path(tempfile.mkdtemp())
        self.assertEqual(archive.read_sessions(folder / "sessions.json"), {})
        (folder / "sessions.json").write_text("[1, 2", encoding="utf-8")
        self.assertEqual(archive.read_sessions(folder / "sessions.json"), {})
        archive.write_sessions(folder / "sessions.json", {"s1": {"kind": "other"}})
        self.assertEqual(archive.read_sessions(folder / "sessions.json"), {"s1": {"kind": "other"}})
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["sessions.json"])
