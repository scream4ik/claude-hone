"""Gates (lib/hone/gates.py): a project's own checks of a step, between its review and its staging."""

import json
import os
import unittest

from hone import archive, config, errlog, evidence, metrics
from support import git, run_hook
from test_record import ProgressCase

QA = "Check step S1 of plans/implementation-plan.md at the gate qa.\nRun `hone brief qa S1` and follow the brief."
APPROVED = "VERDICT: APPROVED\nBLOCKING: none\nCLEANUP: none\nCHECKED: started the shop"
ASKED = "VERDICT: CHANGES_REQUESTED\nBLOCKING: 1. HIGH: a discount of 101 is accepted\nCLEANUP: none\nCHECKED: x"


class GateCase(ProgressCase):
    def setUp(self):
        super().setUp()
        self.gates = [{"status": "qa", "agent": "shop-qa"}]
        self.configure(self.gates)

    def configure(self, gates, **more):
        (self.repo / ".claude").mkdir(exist_ok=True)
        package = {"name": "shop", "path": ".", **({"gates": gates} if gates is not None else {})}
        (self.repo / ".claude" / "hone.json").write_text(json.dumps({"packages": [package], **more}), encoding="utf-8")

    def report(self, kind, report="STATUS: DONE", step="S1", **more):
        head = dict(line.split(": ", 1) for line in report.splitlines()[:1])
        sha = archive.plan_sha(self.plans)
        self.log(kind=kind, step=step, head=head, report=report, agent_id=os.urandom(4).hex(), plan_sha=sha, **more)

    def approved(self, *kinds, step="S1"):
        for kind in kinds:
            self.report(kind, APPROVED if kind not in ("implement", "fix") else "STATUS: DONE", step)

    def launch(self, message, agent="shop-qa", key="prompt"):
        payload = {
            "tool_name": "Agent",
            "tool_input": {key: message, "subagent_type": agent},
            "cwd": str(self.repo),
        }
        result = run_hook("mark_launch.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        self.assertEqual(errlog.read(), [])

    def brief(self, *args):
        result = self.hone("brief", *args, cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def stage(self, *paths):
        return self.hone("stage", *paths, cwd=self.repo)

    def staged(self):
        return git("diff", "--cached", "--name-only", cwd=self.repo).split()


class ConfigurationTest(GateCase):
    def problem(self, gates):
        self.configure(gates)
        with self.assertRaises(config.ConfigError) as caught:
            config.load(self.repo)
        return str(caught.exception)

    def test_reads_the_gates_of_a_package(self):
        self.assertEqual(config.load(self.repo)["packages"][0]["gates"], self.gates)
        self.assertEqual(config.gate_statuses(self.repo), ["qa"])
        self.configure(None)
        self.assertNotIn("gates", config.load(self.repo)["packages"][0])

    def test_says_what_is_wrong_with_a_gate(self):
        for gates, said in (
            ("qa", "packages[0].gates must be a list"),
            (["qa"], "gates[0] must have a status and an agent"),
            ([{"status": "qa"}], "gates[0] must have a status and an agent"),
            ([{"status": "qa", "agent": "a", "when": "end"}], "and nothing else"),
            ([{"status": "QA test", "agent": "a"}], "gates[0].status must be one word in small letters"),
            ([{"status": "review", "agent": "a"}], "'review' is a word of hone's own"),
            ([{"status": "implement", "agent": "a"}], "'implement' is a word of hone's own"),
            ([{"status": "qa", "agent": ""}], "gates[0].agent must be a non-empty string"),
            ([{"status": "qa", "agent": "a"}, {"status": "qa", "agent": "b"}], "gates[1].status 'qa' is used twice"),
        ):
            self.assertIn(said, self.problem(gates))
        self.assertEqual(config.gate_statuses(self.repo), [])  # a file it cannot read names none

    def test_hone_config_gives_the_rules_only_to_a_project_with_gates(self):
        said = self.hone("config", cwd=self.repo).stdout
        self.assertIn("- shop: `qa` by `shop-qa`", said)
        self.assertIn("SKIP: <step> | <gate>", said)
        self.assertIn("missing from the project's .claude/: agent shop-qa", said)
        self.configure([{"status": "qa", "agent": "general-purpose"}])
        self.assertNotIn("missing", self.hone("config", cwd=self.repo).stdout)
        self.configure(None)
        self.assertNotIn("ate", self.hone("config", cwd=self.repo).stdout.replace("git_root", ""))


class OrderTest(GateCase):
    def test_a_step_passes_its_gate_before_it_is_done(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.refused("the gate `qa` of the package shop has not approved S1", "S1=done")
        self.approved("qa")
        self.assertIn("S1 done", self.record("S1=done"))

    def test_the_message_for_the_next_gate_comes_with_what_the_review_brought(self):
        self.record("S1=review")
        self.approved("implement", "review")
        said = self.record("-", stdin="NOTE: S1 | review 1 APPROVED\n")
        self.assertIn("Its next gate is `qa`: launch `shop-qa` with this message:", said)
        for line in QA.splitlines()[0], "Run `hone brief qa S1` and follow the brief it prints.":
            self.assertIn(f"  {line}", said)
        self.assertIn("next gate is `qa`", self.progress().stdout)  # and without an entry
        self.launch(QA)
        self.assertNotIn("next gate", self.progress().stdout)  # it is at work
        self.approved("qa")
        self.assertIn(
            "S1 has passed its gates and is still `qa`. Stage it and record `S1=done` (2.5).", self.progress().stdout
        )

    def test_a_resumed_run_gets_the_message_of_the_gate_that_was_at_work_again(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.launch(QA)
        self.assertNotIn("next gate", self.progress().stdout)  # for all hone can tell, it is at work
        self.assertIn("next gate is `qa`: launch `shop-qa`", self.record("S1=review"))
        self.assertIn("`<step>=review`: hone prints", self.hone("config", cwd=self.repo).stdout)

    def test_several_gates_run_in_their_order(self):
        self.configure([*self.gates, {"status": "security", "agent": "guard"}])
        self.record("S1=review")
        self.approved("implement", "review")
        self.assertIn("next gate is `qa`", self.progress().stdout)
        self.launch(QA)
        self.approved("qa")
        self.assertIn("next gate is `security`: launch `guard`", self.progress().stdout)
        self.refused("the gate `security`", "S1=done")
        self.approved("security")
        self.record("S1=done")

    def test_a_fix_takes_the_step_through_the_review_and_every_gate_again(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.report("qa", ASKED)
        self.refused("has not approved S1", "S1=done")
        self.approved("fix")
        self.refused("needs a review that approves its present code first", "S1=done")
        self.assertNotIn("next gate", self.progress().stdout)
        self.approved("review")
        self.assertIn("next gate is `qa`", self.progress().stdout)
        self.refused("has not approved S1", "S1=done")
        self.approved("qa")
        self.record("S1=done")

    def test_a_review_that_asks_for_changes_opens_no_gate(self):
        self.record("S1=review")
        self.approved("implement")
        self.report("review", ASKED)
        self.assertNotIn("next gate", self.progress().stdout)
        self.refused("needs a review that approves its present code first", "S1=done")

    def test_an_approval_from_before_the_last_fix_does_not_count(self):
        self.record("S1=review")
        self.approved("implement", "review", "qa", "fix", "review")
        self.refused("has not approved S1", "S1=done")

    def test_the_user_can_let_a_step_through(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.refused("no gate 'security' in `hone config`: qa", "-", stdin="SKIP: S1 | security | go on\n")
        self.refused("SKIP takes 3 parts", "-", stdin="SKIP: S1 | qa\n")
        said = self.record("S1=done", "-", stdin="SKIP: S1 | qa | no staging today | go on\n")
        self.assertIn("S1 goes on without the gate qa", said)
        self.assertIn("gate qa skipped: no staging today", self.step("S1")["notes"])

    def test_a_step_that_writes_nothing_has_no_gate(self):
        self.record("EV=review")
        self.approved("implement", "review", step="EV")
        self.record("EV=done")

    def test_an_extra_step_has_the_gates_of_its_package(self):
        self.record("-", stdin="STEP: X2 | user | asked for\n")
        self.log(kind="implement", step="X2", head={"STATUS": "DONE"}, report="STATUS: DONE",
                 step_text="Do: x\nWrites: a.py\nDone when: y")  # fmt: skip
        self.record("X2=review")
        self.approved("review", step="X2")
        self.assertIn("`hone brief qa X2 --package shop`", self.progress().stdout)
        self.refused("the gate `qa`", "X2=done")

    def test_says_when_it_cannot_tell_the_package_of_a_step(self):
        (self.repo / "api").mkdir()
        packages = [{"name": "api", "path": "api", "gates": self.gates}, {"name": "shop", "path": "."}]
        (self.repo / ".claude" / "hone.json").write_text(json.dumps({"packages": packages}), encoding="utf-8")
        self.record("S1=review")
        self.approved("implement", "review")
        self.assertIn("S1 done (hone cannot tell its package, so it asked for no gate)", self.record("S1=done"))

    def test_a_cleanup_round_that_is_due_comes_before_the_gate(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.assertNotIn("cleanup round", self.progress().stdout.split("hone progress S1=done")[0])
        said = self.record("-", stdin="CLEANUP: S1 | shop | a.py | old name\n")
        self.assertIn("If a cleanup round of S1 is due (2.8), it comes first.", said)

    def test_only_the_package_with_the_gate_has_it(self):
        for name in ("api", "web"):
            (self.repo / name).mkdir()
        plan = self.plans / "implementation-plan.md"
        text = plan.read_text(encoding="utf-8").replace("| a.py |", "| api/a.py |").replace("| b.py |", "| web/b.py |")
        plan.write_text(text, encoding="utf-8")
        packages = [{"name": "api", "path": "api", "gates": self.gates}, {"name": "web", "path": "web"}]
        (self.repo / ".claude" / "hone.json").write_text(json.dumps({"packages": packages}), encoding="utf-8")
        for step in ("S1", "S2"):
            self.record(f"{step}=review")
            self.approved("implement", "review", step=step)
        self.record("S2=done")
        self.refused("the gate `qa` of the package api", "S1=done")

    def test_without_reports_in_the_log_nothing_is_held(self):
        self.record("S1=review")
        self.record("S1=done")

    def test_without_gates_nothing_changes(self):
        self.configure(None)
        self.record("S1=review")
        self.approved("implement", "review")
        self.assertNotIn("gate", self.record("S1=done"))
        self.refused("S1=qa: a step is pending, coding, review, arbitration, done, blocked, left, or `fix`", "S1=qa")


class StageTest(GateCase):
    def setUp(self):
        super().setUp()
        for name in ("a.py", "b.py", "other.py"):
            (self.repo / name).write_text("x = 1\n", encoding="utf-8")
        self.record("S1=review")
        self.approved("implement", "review")

    def test_stages_a_step_only_after_its_gate(self):
        result = self.stage("a.py", "other.py")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Nothing staged: the gate `qa` of the package shop has not approved S1", result.stderr)
        self.assertEqual(self.staged(), [])
        self.approved("qa")
        self.assertEqual(self.stage("a.py", "other.py").returncode, 0)
        self.assertEqual(self.staged(), ["a.py", "other.py"])

    def test_leaves_the_files_of_no_step_at_work_alone(self):
        self.assertEqual(self.stage("b.py", "other.py").returncode, 0)

    def test_stages_a_step_whose_gate_the_user_gave_up(self):
        self.record("-", stdin="SKIP: S1 | qa | go on\n")
        self.assertEqual(self.stage("a.py").returncode, 0)


class LaunchAndLogTest(GateCase):
    def stop(self, message, report, agent="shop-qa"):
        path = self.tmp / "agent.jsonl"
        record = {"type": "user", "message": {"content": message}, "timestamp": "2026-08-01T10:00:00Z"}
        path.write_text(json.dumps(record) + "\n", encoding="utf-8")
        payload = {
            "agent_transcript_path": str(path),
            "last_assistant_message": report,
            "agent_type": agent,
            "agent_id": "a1",
            "cwd": str(self.repo),
        }
        run_hook("log_subagent.py", payload, env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertEqual(errlog.read(), [])
        return json.loads((self.plans / "events.jsonl").read_text(encoding="utf-8").splitlines()[-1])

    def test_the_launch_sets_the_gates_status(self):
        self.launch(QA)
        self.assertEqual(self.step("S1")["status"], "qa")
        self.launch("Step S1 of plans/implementation-plan.md: these changes are requested:\n- x", key="message")
        self.assertEqual(self.step("S1")["status"], "coding")
        self.launch("Try step S1 in the shop")  # in other words: the agent says what it is
        self.assertEqual(self.step("S1")["status"], "qa")

    def test_a_gate_the_configuration_does_not_name_sets_nothing(self):
        self.record("S1=review")
        self.launch(QA.replace("qa", "security"), agent="other")
        self.assertEqual(self.step("S1")["status"], "review")

    def test_logs_the_report_under_the_gates_status(self):
        for message in (QA, "Try S1.\nRun `hone brief qa S1` and follow it.", "Try step S1 in the shop"):
            event = self.stop(message, ASKED)
            self.assertEqual((event["kind"], event["step"]), ("qa", "S1"))
            self.assertEqual(event["head"], {"VERDICT": "CHANGES_REQUESTED"})

    def test_an_agent_that_is_the_reviewer_too_logs_a_review(self):
        self.configure([{"status": "qa", "agent": "hone:code-reviewer"}])
        self.assertEqual(self.stop("Look at step S1", APPROVED, "hone:code-reviewer")["kind"], "review")
        self.assertEqual(self.stop(QA, APPROVED, "hone:code-reviewer")["kind"], "qa")

    def test_a_gate_agents_status_line_is_no_coders_report(self):
        self.assertEqual(self.stop("Try step S1 in the shop", "STATUS: DONE\nit works")["kind"], "qa")

    def test_the_general_agent_is_a_gate_only_with_the_gates_message(self):
        self.configure([{"status": "qa", "agent": "general-purpose"}])
        self.record("S1=review")
        self.launch("Find out where step S1 reads its limit", agent="general-purpose")
        self.assertEqual(self.step("S1")["status"], "review")
        self.assertEqual(self.stop(QA, APPROVED, "general-purpose")["kind"], "qa")
        self.stop("Find out where step S1 reads its limit", ASKED, "general-purpose")
        self.assertEqual(len((self.plans / "events.jsonl").read_text(encoding="utf-8").splitlines()), 1)
        self.launch(QA, agent="general-purpose")
        self.assertEqual(self.step("S1")["status"], "qa")

    def test_a_step_at_a_gate_is_at_work_while_another_waits_for_the_user(self):
        self.launch(QA)
        said = self.record("-", stdin="STOP: S2 | which limit? | touches: only this step\n")
        self.assertNotIn("Nothing runs", said)

    def test_the_check_of_the_file_knows_the_status(self):
        self.launch(QA)
        path = self.plans / "progress.md"
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(path)}, "cwd": str(self.repo)}
        self.assertEqual(run_hook("check_progress.py", payload).stdout, "")
        self.configure(None)
        self.assertIn("status is none of", run_hook("check_progress.py", payload).stdout)


class BriefTest(GateCase):
    def test_the_gate_gets_the_step_and_its_own_reply_format(self):
        self.report("implement", "STATUS: DONE\nEXTRA FILES: c.py: needed\nDONE WHEN: `t`: pass\nTESTS: t1")
        text = self.brief("qa", "S1")
        for part in (
            "# Brief: gate qa, step S1",
            "at the project's gate `qa`",
            "### S1: limit",
            "EXTRA FILES (implement): c.py: needed",
            "`t`: pass",
            "Reply in exactly this format:\nVERDICT:",
            "Your folder for temporary files",
        ):
            self.assertIn(part, text)
        self.assertNotIn("last report", text)
        self.assertNotIn("{", text.split("## The plan's header")[0])

    def test_a_second_check_gets_the_first_one_and_what_changed(self):
        (self.repo / "a.py").write_text("LIMIT = 101\n", encoding="utf-8")
        self.brief("qa", "S1")
        self.approved("implement", "review")
        self.report("qa", ASKED)
        (self.repo / "a.py").write_text("LIMIT = 100\n", encoding="utf-8")
        self.approved("fix")
        self.brief("review", "S1")  # the review's own record of what it saw is another
        self.approved("review")
        text = self.brief("qa", "S1")
        self.assertIn("BLOCKING: 1. HIGH: a discount of 101 is accepted", text)
        self.assertIn("-LIMIT = 101\n+LIMIT = 100", text)

    def test_the_coder_gets_what_the_gate_found(self):
        self.approved("implement", "review")
        self.report("qa", ASKED)
        for extra in ((), ("--resumed",)):
            text = self.brief("fix", "S1", *extra)
            self.assertIn("From the project's gate `qa`", text)
            self.assertIn("1. HIGH: a discount of 101 is accepted", text)

    def test_the_review_after_that_fix_sees_what_the_gate_asked_for(self):
        self.brief("review", "S1")
        self.approved("implement", "review")
        self.report("qa", ASKED)
        self.approved("fix")
        text = self.brief("review", "S1")
        self.assertIn("## The gate `qa`, after that review", text)
        self.assertIn("a discount of 101 is accepted", text)
        self.approved("review")
        self.assertNotIn("## The gate `qa`", self.brief("review", "S1"))  # the review since then has seen to it

    def test_an_unknown_kind_is_refused(self):
        result = self.hone("brief", "security", "S1", cwd=self.repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no kind of brief: implement, fix, review, qa.", result.stderr)


class ArchiveTest(GateCase):
    def test_the_summary_and_the_evidence_show_what_a_gate_found(self):
        self.record("S1=review")
        self.approved("implement", "review")
        self.report("qa", ASKED)
        self.approved("fix", "review", "qa")
        events = [json.loads(line) for line in (self.plans / "events.jsonl").read_text(encoding="utf-8").splitlines()]
        run = metrics.measure_run(self.plans, events)
        self.assertEqual(run["gates"], {"qa": {"reports": 2, "approved": 1, "blocking": 1, "cleanup": 0}})
        self.assertEqual((run["totals"]["reviews"], run["totals"]["blocking"]), (2, 0))  # a gate's are not a review's
        said = evidence.evidence("r1", {}, events)
        self.assertIn("- qa, ?: VERDICT CHANGES_REQUESTED", said)
        self.assertIn("  - BLOCKING: 1. HIGH: a discount of 101 is accepted", said)

    def test_the_end_of_the_run_and_hone_summary_count_them(self):
        self.record("S1,S2,X1,EV=left")
        self.approved("implement", "review")
        self.report("qa", ASKED)
        self.configure(None)  # an archived run stays readable without its configuration
        finished = self.hone("finish", "--status", "done", cwd=self.repo)
        self.assertEqual(finished.returncode, 0, finished.stderr)
        self.assertIn("0 blocking review findings, 1 blocking finding at the gate qa,", finished.stdout)
        said = self.hone("summary", cwd=self.repo).stdout
        self.assertIn("## Gates", said)
        self.assertRegex(said, r"\| qa \| 1 \| 0 \| 1 \| 0 \|")


if __name__ == "__main__":
    unittest.main()
