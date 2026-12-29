"""The gates of a step: checks of the project's own, each by its own agent, between a step's review and its staging.

`.claude/hone.json` names them for a package: `"gates": [{"status": "qa", "agent": "shop-qa"}]`. A gate gets its brief
from `hone brief <status> <step>` and answers in the reviewer's format, so its verdict takes the paths a review's takes.

The orchestrator knows the gates only from what hone prints, and only in a project that has some: `hone config` gives
the rules, `hone progress` the message that launches a step's next gate. `hone progress S1=done` and `hone stage` refuse
a step whose gates have not passed it. A gate has passed a step when its last report on it is APPROVED and no coder has
worked on the step since; a gate the user gave up is in the step's Notes. Standard library only.
"""

import re
from pathlib import Path

from hone import archive, brief, config, metrics, plancheck, plandoc, progress

RULES = """\
Gates, for /hone:development:
{gates}
A gate is one more check of a step of its package, by the agent named above: after the review approves the step and
before `hone stage`. Several gates of a package run one after another, in this order.
- When a review approves such a step, record its items as always. `hone progress`, also without an entry, then prints
  the message for the step's next gate: launch the agent it names with that message, as you launch a reviewer. The
  launch sets the step's status to the gate's.
- Act on the gate's reply as on a review (2.4). CHANGES_REQUESTED is a fix round (`S1=fix`) that counts toward the same
  limit of 2; after it the step gets a new review and then its gates again. PLAN_PROBLEM goes to arbitration, "BLOCKED:"
  is a stop.
- A cleanup round (2.8) of the step comes before its gates.
- When you resume a run in a new session, an agent of the old one is gone. For a step that shows a gate's status, record
  `<step>=review`: hone prints the message for its gate again.
- Stage the step and record it `done` once its last gate has approved it: before that hone refuses both. Only when the
  user says to go on without a gate, record `SKIP: <step> | <gate> | <the user's words>`.
"""
MESSAGE = """\
Check step {step} of plans/implementation-plan.md at the gate {gate}.
Run `hone brief {gate} {step}{package}` and follow the brief it prints. If the command fails, reply
only "BLOCKED:" and its output."""
SKIPPED = "gate {gate} skipped: "  # in the Notes of a step, before the user's words


def rules(packages):
    """What `hone config` prints for the orchestrator of a project with gates; "" without one."""
    named = [
        f"- {package['name']}: "
        + ", then ".join(f"`{gate['status']}` by `{gate['agent']}`" for gate in package["gates"])
        for package in packages
        if package.get("gates")
    ]
    return RULES.format(gates="\n".join(named)) if named else ""


def skipped(notes, gate):
    return SKIPPED.format(gate=gate) in notes


class Step:
    """STEP of the run in PLANS and its gates."""

    def __init__(self, plans, step, packages):
        self.name = step
        self.events = [
            event
            for event in metrics.agent_reports(archive.read_events(plans / "events.jsonl"))
            if event.get("step") == step
        ]
        self.place = brief.Place(plans, step, self.events, packages or [])
        self.package = self.place.package
        self.writes = self.place.writes or self.place.row.get("writes", "")
        # A step that writes nothing, a verification, has nothing of its own to check.
        nothing = self.writes and brief.WRITES_NOTHING.match(self.writes)
        self.gates = [] if nothing else list((self.package or {}).get("gates", ()))

    def last(self, *kinds):
        """The place and the verdict of the step's last report of one of KINDS; (-1, "") without one."""
        found = [(at, event) for at, event in enumerate(self.events) if event.get("kind") in kinds]
        return (found[-1][0], (found[-1][1].get("head") or {}).get("VERDICT", "")) if found else (-1, "")

    def reviewed(self):
        """Whether the step's last review approved it, with no coder at work on it since."""
        at, verdict = self.last("review")
        return verdict == "APPROVED" and at > self.last(*brief.CODER_KINDS)[0]

    def next_gate(self, notes):
        """The first gate that has not passed the step, by its reports and NOTES, its Notes cell; None when all have."""
        worked = self.last(*brief.CODER_KINDS)[0]
        for gate in self.gates:
            at, verdict = self.last(gate["status"])
            if not (verdict == "APPROVED" and at > worked) and not skipped(notes, gate["status"]):
                return gate
        return None

    def message(self, gate):
        # hone finds the package of an extra step by its text; the name spares it the guess.
        package = f" --package {self.package['name']}" if self.place.extra else ""
        return MESSAGE.format(step=self.name, gate=gate["status"], package=package)

    def how(self, gate):
        text = "\n".join(f"  {line}" for line in self.message(gate).splitlines())
        return f"launch `{gate['agent']}` with this message:\n{text}"


def has_gates(packages):
    return any(package.get("gates") for package in packages or [])


def rows(lines):
    """The steps of LINES, a plans/progress.md, as (step, status, notes)."""
    return [
        (progress.bare(row["Step"]), progress.status_of(row["Status"]), row.get("Notes", ""))
        for row in metrics.table_with("\n".join(lines), "Step", "Wave", "Status")
    ]


def unfinished(plans, step, packages, notes):
    """Why STEP, with NOTES in its row, may not be staged or `done` yet; "" when its gates have passed it."""
    if not has_gates(packages):
        return ""
    state = Step(plans, step, packages)
    gate = state.next_gate(notes)
    if not gate or not state.events:  # without a report of the step in the log hone cannot tell what passed it
        return ""
    why = f"the gate `{gate['status']}` of the package {state.package['name']} has not approved {step}"
    if not state.reviewed():
        return f"{why}. The step needs a review that approves its present code first (2.3), then the gate."
    return f"{why}. Wait for its report if it is at work, or {state.how(gate)}"


def reminders(plans, lines, packages):
    """For each step whose review or last gate has approved it, what comes next: its next gate, or `done`. A step
    recorded `done` before its review went back to `review` at the launch, and its orchestrator took it for done."""
    statuses = {gate["status"] for package in packages or [] for gate in package.get("gates", ())}
    waits = progress.open_items("\n".join(lines), "Cleanup")
    said = []
    for step, status, notes in rows(lines):
        if status != "review" and status not in statuses:
            continue
        state = Step(plans, step, packages)
        gate = state.next_gate(notes)
        if not state.reviewed():
            continue
        due = f"If a cleanup round of {step} is due (2.8), it comes first. " if waits else ""
        if gate and gate["status"] != status:
            said.append(f"{step} is approved so far. {due}Its next gate is `{gate['status']}`: {state.how(gate)}")
        elif not gate:
            passed = "has passed its gates" if state.gates else "is approved"
            said.append(f"{step} {passed} and is still `{status}`. {due}Stage it and record `{step}=done` (2.5).")
    return said


def unready(root, paths):
    """Why PATHS may not be staged: a step at work now that writes one of them and has a gate to pass; "" otherwise."""
    try:
        packages = config.load(root)["packages"]
    except config.ConfigError:
        return ""
    plans = Path(root) / "plans"
    if not has_gates(packages):
        return ""
    for step, status, notes in rows(plandoc.read_lines(plans / "progress.md")):
        if status in ("pending", "blocked", "done", "left", ""):
            continue
        writes = plancheck.paths(Step(plans, step, packages).writes)
        if any(plancheck.names(re.sub(r"^\./", "", path), writes) for path in paths):
            why = unfinished(plans, step, packages, notes)
            if why:
                return why
    return ""
