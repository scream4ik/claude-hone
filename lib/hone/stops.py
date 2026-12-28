"""Which steps of a /hone:development run may start while a step waits for the user's answer.

A question about one step used to hold the whole run, for a night at times, also the steps of other packages that it
had nothing to do with. The orchestrator does not read the code and cannot judge that, but it knows what the question
is about: the arbiter names it, and a review's open issues concern the step alone. It records that with the stop
(`touches: 2.3, REQ-4`), and this module finds the steps that have to wait, in the plan:

- those that depend on the stopped step, directly or through others;
- those of its package, because its unfinished edits are in the work tree;
- those that use what the question touches: an ID or a contract item they cite, a name of the code in that item, a file
  they write, a done step they build on or share a package with.

A stop that does not say what it touches holds every step. Standard library only.
"""

import re

from hone import archive, brief, metrics, plancheck, plandoc, progress

GIVEN = re.compile(r"\s*\|\s*touches:([^|]*)$", re.IGNORECASE)  # as the orchestrator records it: `| touches: 2.3, S2`
KEPT = re.compile(r"\s*\[touches: ([^\]]*)\]$")  # as the Reason of the Stops table keeps it
ONLY_STEP = "only this step"
ONLY = re.compile(r"only\b", re.IGNORECASE)
UNSAID = re.compile(
    r"[\W_]*(?:(?:none|nothing|unknown|unclear)\b.*)?$", re.IGNORECASE | re.DOTALL
)  # no answer, not "only this step"
NOUN = re.compile(
    r"^(?:the |done |plan |contract |section |sections |item |items |step |steps |file |§\s*)+", re.IGNORECASE
)
CONTRACT = re.compile(r"(?<![\w.$-])2\.\d+(?:\.\d+)*(?![\w%]|\.\d)")  # an item of the plan's section 2: 2.3, 2.3.1
CONTRACT_RANGE = re.compile(r"(?<![\w.$-])2\.(\d+)\s*(?:to|–|—|-)\s*2\.(\d+)(?![\w%]|\.\d)")
CODE = re.compile(r"`([^`\n]+)`")
# A name that says something: with an underscore or a capital inside. `str` and `None` are in every step.
NAME = re.compile(r"\b(?:[A-Za-z]\w*_\w+|[A-Za-z][a-z0-9]+[A-Z]\w*)\b")
PATH = re.compile(r"/|\.[A-Za-z]\w{0,4}$")
IDLE = ("", "pending", "blocked", "done", "left")  # in any other, a gate's included, an agent is at work on the step
OVER = ("done", "left")


def contract_items(text):
    """The contract items TEXT names by number, those of a range (2.1 to 2.4) included."""
    found = CONTRACT.findall(text)
    for first, last in CONTRACT_RANGE.findall(text):
        found += [f"2.{n}" for n in range(int(first), int(last) + 1)]
    return list(dict.fromkeys(found))


def code_names(text):
    """The names of code in TEXT, those in backticks and in code blocks."""
    code = CODE.findall(text) + re.findall(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", text, re.MULTILINE | re.DOTALL)
    return {name for part in code for name in NAME.findall(part)}


def items(text, step):
    """What TEXT, the part after `touches:` of the stop of STEP, names; an empty list when it is that step alone."""
    if ONLY.match(text.strip()):
        return []
    found = []
    for part in re.split(r"[,;]\s*|\s+and\s+", text):
        part = NOUN.sub("", part.strip("`*. ")).strip("`*. ")
        found += plandoc.ids_in(part, ranges=True) or contract_items(part) or [part]
    return [item for item in dict.fromkeys(found) if item and item != step]


def split_reason(reason, step):
    """The REASON given with a stop of STEP without what it touches, and that: a list, or None when it does not say."""
    match = GIVEN.search(reason)
    if not match or UNSAID.match(match.group(1)):
        return reason.strip(), None
    return reason[: match.start()].strip(), items(match.group(1), step)


def holds_all(plans, step):
    """Why a stop of STEP holds every other step, whatever the orchestrator says it touches: its last report says that a
    command fails for a reason outside the plan and the code, which the next step may meet too, or plans new steps,
    whose place in the order is open until the user accepts them. "" when it does neither."""
    events = metrics.agent_reports(archive.read_events(plans / "events.jsonl"))
    last = next((event for event in reversed(events) if event.get("step") == step), {})
    head, report = last.get("head") or {}, (last.get("report") or "").lstrip("*`# \n")
    if head.get("STATUS") == "BLOCKED" or report.startswith("BLOCKED"):
        return f"{step}'s last report is BLOCKED"
    if head.get("DECISION") == "REPLAN":
        return "the arbiter plans new steps"
    return ""


def kept(reason, touches):
    """The Reason cell of a stop that TOUCHES these."""
    return reason if touches is None else f"{reason} [touches: {', '.join(touches) or ONLY_STEP}]"


class Plan:
    """The steps of the run in PLANS: the plan's own and those the arbiter added, with their rows and text."""

    def __init__(self, plans, packages):
        plan, added = (plandoc.read_lines(plans / name) for name in ("implementation-plan.md", archive.ADDED_STEPS))
        self.packages = packages
        self.rows = {
            name: row
            for name, row in [*brief.graph_rows(plandoc.h2_section(plan, 3)), *brief.graph_rows(added)]
            if "step" in row and "depends on" in row and progress.STEP_NAME.fullmatch(name)
        }
        steps = plandoc.h2_section(plan, 4) or plan
        self.blocks = {
            name: "\n".join(plandoc.step_block(steps, name) or plandoc.step_block(added, name)) for name in self.rows
        }
        self.plan = plan
        self.contract = plandoc.items(plandoc.h2_section(plan, 2))
        self.text = "\n".join([*plan, *added, *plandoc.read_lines(plans / "requirements.md")])

    def knows(self, item):
        """Whether the plan or the requirements name ITEM. A slip in an ID would let steps go on that have to wait."""
        if CONTRACT.fullmatch(item):
            return item in contract_items(self.text)
        return item in self.rows or bool(re.search(rf"(?<![\w-]){re.escape(item)}(?![\w-])", self.text))

    def depends(self, step):
        """The steps STEP depends on directly."""
        text = self.rows.get(step, {}).get("depends on", "")
        return [name for name in re.findall(r"[\w-]+", text) if name in self.rows and name != step]

    def before(self, step):
        """Every step STEP depends on, directly or through others."""
        found, look_at = set(), self.depends(step)
        while look_at:
            name = look_at.pop()
            if name not in found:
                found.add(name)
                look_at += self.depends(name)
        return found

    def writes(self, step):
        return plancheck.paths(self.rows.get(step, {}).get("writes", ""))

    def package(self, step):
        package = brief.row_package(self.packages, self.rows, step) if self.packages else None
        return package["name"] if package else None

    def cites(self, step, item):
        """Whether the text of STEP names ITEM: an ID, or a contract item, one above it or one below it."""
        block = self.blocks.get(step, "")
        if not CONTRACT.fullmatch(item):
            return item in plandoc.ids_in(block, ranges=True)
        return any(
            f"{one}.".startswith(f"{item}.") or f"{item}.".startswith(f"{one}.") for one in contract_items(block)
        )

    def contract_text(self, item):
        """The text of ITEM in section 2: the part under its heading (`### 2.3 …`), its row or its list item. "" when
        ITEM is nothing of section 2; None when it is, by its number, but has no heading there."""
        if not CONTRACT.fullmatch(item):
            return self.contract[item].text if item in self.contract else ""
        lines = plandoc.h2_section(self.plan, 2)
        head = re.compile(rf"(#+)\s+[*`]*{re.escape(item)}(?![\w-]|\.\d)")
        at = next((i for i, line in enumerate(lines) if head.match(line)), None)
        if at is None:
            return None
        level = len(head.match(lines[at]).group(1))
        end = next((i for i in range(at + 1, len(lines)) if re.match(rf"#{{1,{level}}}\s", lines[i])), len(lines))
        return "\n".join(lines[at:end])

    def shares(self, step, item):
        """Why STEP may use the contract item ITEM without citing it: a name of the code that both write; else ""."""
        text = self.contract_text(item)
        if text is None:
            return f"section 2 has no heading {item} to compare it with"
        both = code_names(text) & code_names(self.blocks.get(step, ""))
        return f"names `{min(both)}`, as {item} does" if both else ""

    def why_waits(self, step, stopped, touches, fresh=()):
        """Why STEP has to wait for the answer about the step STOPPED, whose question TOUCHES these; "" when it need
        not. FRESH: the steps that have not started, which have no work yet that an answer could change."""
        if touches is None:
            return f"the stop of {stopped} does not say what it touches"
        before = self.before(step)
        if stopped in before:
            return f"depends on {stopped}"
        package, other = self.package(step), self.package(stopped)
        if not package or not other:
            return f"the package of {step if other else stopped} is not known"
        if package == other:
            return f"same package as {stopped}"
        for item in touches:
            if item in self.rows:
                if item == step:
                    return "the question touches it"
                if item in before:
                    return f"depends on {item}"
                if item not in fresh and self.package(item) in (package, None):
                    return f"same package as {item}"
            elif PATH.search(item):
                if plancheck.names(item, self.writes(step)):
                    return f"writes {item}"
            elif self.cites(step, item):
                return f"uses {item}"
            elif self.shares(step, item):
                return self.shares(step, item)
        return ""


class Run:
    """The state of a run whose plans/progress.md holds LINES: which steps wait for the user, and which may start."""

    def __init__(self, plans, lines, packages):
        text = "\n".join(lines)
        self.status = {
            progress.bare(row["Step"]): progress.status_of(row["Status"])
            for row in metrics.table_with(text, "Step", "Wave", "Status")
        }
        self.open = {}  # each stop without an answer whose step is still blocked: what it touches
        for row in metrics.table_with(text, "Step", "Reason", "Resolution"):
            step = progress.bare(row["Step"])
            if self.status.get(step) == "blocked" and progress.status_of(row["Resolution"]) in progress.UNANSWERED:
                match = KEPT.search(row["Reason"].strip())
                self.open[step] = items(match.group(1), step) if match else None
        self.plan = Plan(plans, packages) if self.open else None

    def why_waits(self, step):
        """Why STEP may not start before the user has answered; "" when no open question is in its way."""
        if not self.open or step in self.open:
            return ""
        fresh = [one for one in self.plan.rows if self.status.get(one, "pending") == "pending"]
        return next(filter(None, (self.plan.why_waits(step, one, what, fresh) for one, what in self.open.items())), "")

    def report(self):
        """What the open questions mean for the other steps, as lines; none without an open question."""
        if not self.open:
            return []
        waiting, going = {}, []
        for step in self.plan.rows:
            if self.status.get(step, "pending") == "pending":
                why = self.why_waits(step)
                if why:
                    waiting.setdefault(why, []).append(step)
                else:
                    going.append(step)
        running = [step for step, status in self.status.items() if status not in IDLE]
        busy = {self.plan.package(step) for step in running}
        ready = []
        for step in going:
            if all(self.status.get(one) == "done" for one in self.plan.depends(step)):
                package = self.plan.package(step)
                if package not in busy:
                    ready.append(step)
                    busy.add(package)
        lines = [f"Waits for the user: {', '.join(self.open)}."]
        if waiting:
            held = "; ".join(f"{', '.join(steps)} ({why})" for why, steps in waiting.items())
            lines.append(f"Do not start before the answer: {held}.")
        if going:
            lines.append(f"The run goes on with: {', '.join(going)}.")
        if ready:
            lines.append(f"Start now: {', '.join(ready)}.")
        elif not running:
            lines.append(
                "Nothing runs and nothing may start: open the dialog with the question now, unless a card already asks it."
            )
        return lines
