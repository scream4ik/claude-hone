"""What a /hone:development run did and cost, measured from its files: the reports in events.jsonl, the tables of
progress.md and the sessions in sessions.json.

Nothing measured is stored: the archive keeps the files, and `hone finish` and `hone summary` measure them on every
call, so a fix to the metrics applies to every run.

Standard library only.
"""

import re

from hone import plandoc

# What the hook records of each sub-agent's cost, summed per step and per run.
USAGE_KEYS = ("seconds", "input_tokens", "cache_read_tokens", "output_tokens")
# A Bash call that ran longer than the Bash tool's longest timeout, 10 minutes, waited: for the user to approve it, or
# while the machine slept. It is no slow command, and its time is left out of the agent's minutes.
BASH_MAX_SECONDS = 600
# What summary sums over sessions; their largest context is kept apart, as the largest of them.
SESSION_KEYS = ("turns",) + USAGE_KEYS
# A sub-agent's task in the Cost by task table. "fix, continued": a coder continued with SendMessage for its fix round;
# "review, again": a review of a step that was reviewed before in the run (after a fix round or an amendment).
TASK_ORDER = ("implement", "fix", "fix, continued", "review", "review, again", "arbitration")
CODER_KINDS = ("implement", "fix")
# The kinds of hone's own sub-agents in events.jsonl. Any other is the status of a gate, a check of the project's own.
OWN_KINDS = (*CODER_KINDS, "review", "arbitration")


def tables(markdown):
    """Every Markdown table in the text, as a list of row dicts keyed by header cell."""
    found, block = [], []
    for line in markdown.splitlines() + [""]:
        if line.strip().startswith("|"):
            block.append(line)
            continue
        if len(block) >= 2:
            cells = [plandoc.cells(row) for row in block]
            header, rows = cells[0], [r for r in cells[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r if c)]
            found.append([dict(zip(header, r)) for r in rows])
        block = []
    return found


def table_with(markdown, *columns):
    for table in tables(markdown):
        if table and all(c in table[0] for c in columns):
            return table
    return []


def to_int(value):
    match = re.search(r"\d+", value or "")
    return int(match.group()) if match else 0


def step_key(cell):
    """The id of a step from a cell that may also hold its title or markup ("S01 Storage: add …", "**E1**",
    "ENG-1")."""
    match = re.search(r"[A-Z]+(?:-?\d+)?[a-z]?", cell or "")
    return match.group() if match else "?"


def section_items(report, field):
    """Number of items under FIELD: in a sub-agent report (0 for "none")."""
    match = re.search(rf"^{field}:(.*?)(?=^[A-Z_]+:|\Z)", report, re.MULTILINE | re.DOTALL)
    if not match:
        return 0
    body = match.group(1).strip()
    # "none", also when prose follows it ("none. The step keeps …"), but not "None of the tests …".
    if not body or re.match(r'"?none\b(?!\s+of\b)', body, re.IGNORECASE):
        return 0
    numbered = re.findall(r"^\s*\d+[.)]\s", body, re.MULTILINE)
    return len(numbered) or 1


def new_tools():
    return {"agents": 0, "calls": 0, "failed": {}, "polls": 0, "repeated": [], "slow": [], "waits": [],
            "result_chars": {}, "reads": []}  # fmt: skip


def waited(tools):
    """The calls of a tool summary that waited (BASH_MAX_SECONDS), and its slow calls that did not. Events logged
    before hone kept the waits apart have them among the slow calls."""
    slow = tools.get("slow", [])
    waits = tools.get("waits", []) + [item for item in slow if item.get("seconds", 0) > BASH_MAX_SECONDS]
    return waits, [item for item in slow if item.get("seconds", 0) <= BASH_MAX_SECONDS]


def add_tools(into, tools):
    """Add one agent's tool summary (an event's "tools", or a sum of them) into INTO."""
    into["agents"] += tools.get("agents", 1)
    calls = tools.get("calls", 0)
    into["calls"] += calls if isinstance(calls, int) else sum(calls.values())
    for kind, n in tools.get("failed", {}).items():
        into["failed"][kind] = into["failed"].get(kind, 0) + n
    into["polls"] += tools.get("polls", 0)
    into["repeated"] += tools.get("repeated", [])
    waits, slow = waited(tools)
    into["slow"] += slow
    into["waits"] += waits
    for tool, chars in tools.get("result_chars", {}).items():
        into["result_chars"][tool] = into["result_chars"].get(tool, 0) + chars
    into["reads"] += tools.get("reads", [])


def agent_reports(events):
    """One event per task of a sub-agent (one orchestrator message), in the order they finished.

    A sub-agent that ends its turn to wait for its own background command stops more than once, and the hook logs
    each stop with the cost of its task so far. The event of a task here is its last report (the last stop with a
    STATUS, VERDICT or DECISION line, or the last stop when none has one) with the cost and tool calls of its last
    stop. A coder continued for a fix round has a task per message, told apart by task_no. An event without an agent
    id, from an older hook, stands alone."""
    groups, order = {}, []
    for index, ev in enumerate(events):
        key = (ev["agent_id"], ev.get("task_no")) if ev.get("agent_id") else f"#{index}"
        if key not in groups:
            groups[key] = []
        groups[key].append(ev)
        order = [k for k in order if k != key] + [key]
    merged = []
    for key in order:
        stops = groups[key]
        report = next((ev for ev in reversed(stops) if ev.get("head")), stops[-1])
        last = stops[-1]
        merged.append({**report, **{field: last[field] for field in ("usage", "tools") if field in last}})
    return merged


def is_gate(ev):
    """Whether EV is the report of a gate. The kind alone says so: an archived run is read without its configuration."""
    return bool(ev.get("kind")) and ev["kind"] not in OWN_KINDS


def task_of(ev, reviewed):
    """The row of the Cost by task table an event goes to; REVIEWED holds the steps reviewed before it."""
    kind = ev.get("kind") or "?"
    if kind == "fix" and (ev.get("task_no") or 0) > 1:
        return "fix, continued"
    if kind == "review":
        again = ev.get("step") in reviewed
        reviewed.add(ev.get("step"))
        return "review, again" if again else kind
    return kind


def measure_run(plans, events):
    """What a run did and cost, from its plan, progress and events.

    summary computes it afresh on every call and run.json does not store it, so a fix to these metrics applies to
    every archived run at once."""
    events = agent_reports(events)
    plan = (plans / "implementation-plan.md").read_text(encoding="utf-8")
    progress_path = plans / "progress.md"
    progress = progress_path.read_text(encoding="utf-8") if progress_path.exists() else ""

    agents = {
        step_key(row.get("Step")): row.get("Agent / skill", "") for row in table_with(plan, "Step", "Agent / skill")
    }

    def new_step(key, row=None):
        row = row or {}
        return {
            "agent": agents.get(key, ""),
            "fix_rounds": to_int(row.get("Fix rounds")),
            "arbitrations": to_int(row.get("Arbitrations")),
            "plan_defects": 0,
            "replans": 0,
            "reviews": [],
            "arbiter_decisions": [],
            "gates": {},
            "models": [],
            **dict.fromkeys(USAGE_KEYS, 0),
        }

    steps, tools, tasks, reviewed, agent_models = {}, {}, {}, set(), {}
    for row in table_with(progress, "Step", "Status"):
        key = step_key(row["Step"])
        steps[key] = new_step(key, row)
    for ev in events:
        key = step_key(ev.get("step"))
        step = steps.setdefault(key, new_step(key))
        if ev.get("tools"):
            located = {
                field: [{**item, "step": key} for item in ev["tools"].get(field, [])]
                for field in ("repeated", "slow", "waits", "reads")
            }
            add_tools(tools.setdefault(ev.get("agent_type") or "?", new_tools()), ev["tools"] | located)
        usage = dict(ev.get("usage") or {})
        if usage:
            waits, _ = waited(ev.get("tools") or {})
            usage["seconds"] = max(0, usage.get("seconds", 0) - sum(item.get("seconds", 0) for item in waits))
        for usage_key in USAGE_KEYS:
            step[usage_key] += usage.get(usage_key, 0)
        task = task_of(ev, reviewed)
        if usage:
            sums = tasks.setdefault(task, {"tasks": 0, "turns": 0, **dict.fromkeys(USAGE_KEYS, 0)})
            sums["tasks"] += 1
            for usage_key in ("turns",) + USAGE_KEYS:
                sums[usage_key] += usage.get(usage_key, 0)
        if usage.get("model"):
            agent = ev.get("agent_type") or ev.get("kind") or "?"
            for models in (step["models"], agent_models.setdefault(agent, [])):
                if usage["model"] not in models:
                    models.append(usage["model"])
        head, report = ev.get("head") or {}, ev.get("report") or ""
        if ev.get("kind") in ("implement", "fix"):
            if ev.get("agent_type"):
                step["agent"] = ev["agent_type"]  # the coder that ran, whatever the plan's cell says
            if head.get("STATUS") == "PLAN_DEFECT":
                step["plan_defects"] += 1
        elif ev.get("kind") == "review":
            step["reviews"].append(
                {"blocking": section_items(report, "BLOCKING"), "cleanup": section_items(report, "CLEANUP")}
            )
        elif is_gate(ev):
            step["gates"].setdefault(ev["kind"], []).append(
                {
                    "approved": head.get("VERDICT") == "APPROVED",
                    "blocking": section_items(report, "BLOCKING"),
                    "cleanup": section_items(report, "CLEANUP"),
                }
            )
        elif ev.get("kind") == "arbitration":
            step["arbiter_decisions"].append(head.get("DECISION", ""))
            step["replans"] += head.get("DECISION") == "REPLAN"

    reviews = [r for s in steps.values() for r in s["reviews"]]
    gates = {}
    for status, reports in (item for s in steps.values() for item in s["gates"].items()):
        sums = gates.setdefault(status, {"reports": 0, "approved": 0, "blocking": 0, "cleanup": 0})
        sums["reports"] += len(reports)
        for name in ("approved", "blocking", "cleanup"):
            sums[name] += sum(report[name] for report in reports)
    totals = {
        "steps": len([s for s in steps if s != "?"]),
        "fix_rounds": sum(s["fix_rounds"] for s in steps.values()),
        "reviews": len(reviews),
        "blocking": sum(r["blocking"] for r in reviews),
        "cleanup_found": sum(r["cleanup"] for r in reviews),
        "plan_defects": sum(s["plan_defects"] for s in steps.values()),
        "arbitrations": sum(s["arbitrations"] for s in steps.values()),
        "escalations": sum(d.count("ESCALATE") for s in steps.values() for d in s["arbiter_decisions"]),
        "replans": sum(s["replans"] for s in steps.values()),
        "amendments": len({row["ID"].split(".")[0] for row in table_with(progress, "ID", "Replaces")}),
        "stops": len(table_with(progress, "Step", "Reason")),
        **{key: sum(s[key] for s in steps.values()) for key in USAGE_KEYS},
    }
    return {
        "events_logged": len(events),
        "events_with_usage": sum(1 for ev in events if ev.get("usage")),
        "totals": totals,
        "steps": steps,
        "gates": gates,
        "tasks": tasks,
        "tools": tools,
        "agent_models": agent_models,
    }


def new_session_sums():
    return {"sessions": 0, "models": [], "max_context": 0, **dict.fromkeys(SESSION_KEYS, 0)}


def add_usage(into, usage):
    into["sessions"] += 1
    for key in SESSION_KEYS:
        into[key] += usage.get(key, 0)
    into["max_context"] = max(into["max_context"], usage.get("max_context", 0))
    if usage.get("model") and usage["model"] not in into["models"]:
        into["models"].append(usage["model"])


def measure_sessions(sessions, events):
    """What the sessions of a run cost: their main conversations by kind, all their sub-agents, and of the
    /hone:development sub-agents the ones no event logged (launched outside the orchestrator's templates, or while
    its hook was missing). Sub-agents of other sessions, such as the architect's searches, are no pipeline agents."""
    logged = {ev.get("agent_id") for ev in events}
    kinds, phases, subagents, unlogged = {}, {}, new_session_sums(), new_session_sums()
    for session in sessions.values():
        kind = session.get("kind") or "other"
        add_usage(kinds.setdefault(kind, new_session_sums()), session.get("usage") or {})
        for phase, usage in (session.get("phases") or {}).items():
            add_usage(phases.setdefault(f"{kind}: {phase}", new_session_sums()), usage)
        for agent_id, agent in (session.get("subagents") or {}).items():
            add_usage(subagents, agent.get("usage") or {})
            if kind == "development" and agent_id not in logged:
                add_usage(unlogged, agent.get("usage") or {})
    return {"kinds": kinds, "phases": phases, "subagents": subagents, "unlogged": unlogged}


def counted(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def tokens(n):
    return f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.0f}k"
