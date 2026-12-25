"""hone evidence: the problems a run's sub-agents reported, without the rest of their reports."""

from hone import evidence
from support import TempHomeCase

REVIEW = (
    "VERDICT: CHANGES_REQUESTED\nBLOCKING:\n1. HIGH notes.py: strips the text.\n   Keep it verbatim.\nCLEANUP: none\n"
    "FOUND: 1. Tidy: an older copy\nNON_BLOCKING: none\nCHECKED: the store is covered.\n"
)


def event(kind, step, report, head, **more):
    return {"kind": kind, "step": step, "report": report, "head": head, "agent_type": "hone:agent", **more}


EVENTS = [
    event("implement", "S1", "STATUS: DONE\nDONE WHEN: `pytest`: pass\nPLAN_DEFECT: none\n", {"STATUS": "DONE"}),
    event("implement", "S2", "STATUS: PLAN_DEFECT\nPLAN_DEFECT: the search cannot pass\n", {"STATUS": "PLAN_DEFECT"},
          usage={"model": "claude-x"}),
    event("review", "S1", REVIEW, {"VERDICT": "CHANGES_REQUESTED"}, report_truncated=True,
          tools={"polls": 2, "failed": {"exit code": 9, "missing tool": 1},
                 "repeated": [{"command": "git diff", "times": 3}]}),
    event("arbitration", "S2", "DECISION: AMEND\nAMENDMENT: S2 Do\n", {"DECISION": "AMEND"}),
    event("arbitration", "S2", "DECISION: ESCALATE\nESCALATE: it touches REQ-1\n", {"DECISION": "ESCALATE"}),
]  # fmt: skip


class EvidenceTest(TempHomeCase):
    def test_prints_the_problems_step_by_step_and_nothing_else(self):
        run = {"task_type": "feature", "status": "done", "plugin_version": "1.0.0"}
        text = evidence.evidence("a-run", run, EVENTS)
        self.assertIn("# Evidence of a-run\n\nfeature, done, plugin 1.0.0. ", text)
        self.assertEqual(
            text[text.index("## S1") :],
            "## S1\n\n"
            "- implement, hone:agent: STATUS DONE\n"
            "- review, hone:agent: VERDICT CHANGES_REQUESTED; tools: 2 polls, 1x missing tool, 3x `git diff`\n"
            "  - BLOCKING: 1. HIGH notes.py: strips the text.\n"
            "    Keep it verbatim.\n"
            "  - FOUND: 1. Tidy: an older copy\n"
            "  - (the log cut this report short)\n\n"
            "## S2\n\n"
            "- implement, hone:agent (claude-x): STATUS PLAN_DEFECT\n"
            "  - PLAN_DEFECT: the search cannot pass\n"
            "- arbitration, hone:agent: DECISION AMEND\n"
            "- arbitration, hone:agent: DECISION ESCALATE\n"
            "  - REPLY: ESCALATE: it touches REQ-1\n",
        )

    def test_reads_an_archived_run_by_its_id(self):
        repo = self.make_repo()
        self.write_run(repo, events=EVENTS)
        self.hone("finish", "--status", "done", cwd=repo)
        run_id = self.hone("runs", cwd=repo).stdout.split()[0]
        result = self.hone("evidence", run_id, cwd=repo)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("  - BLOCKING: 1. HIGH notes.py", result.stdout)
        self.assertIn("No archived run nowhere.", self.hone("evidence", "nowhere", cwd=repo).stderr)

    def test_a_run_without_events_says_so(self):
        repo = self.make_repo()
        self.write_run(repo)
        self.hone("finish", "--status", "done", cwd=repo)
        run_id = self.hone("runs", cwd=repo).stdout.split()[0]
        self.assertIn("has no events", self.hone("evidence", run_id, cwd=repo).stderr)
