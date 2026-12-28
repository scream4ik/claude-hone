"""`hone evidence RUN_ID`: what /hone:retro looks for in the reports of an archived run, without the rest of them.

events.jsonl holds every report whole, with its cost and tool calls: megabytes for a few runs, which no session can
read. This prints, step by step, what each sub-agent answered and only the fields that name a problem, plus the tool
calls that went wrong. What approved work looked like (CHECKED, DONE WHEN, TESTS, FILES CHANGED) stays in events.jsonl.

Standard library only.
"""

import json

from hone import archive, brief, metrics

# The fields of a report that name a problem, by the kind of its task, as briefs/*-reply.md and agents/ define them.
CODER = ("PLAN_DEFECT", "BLOCKER")
REVIEWER = ("BLOCKING", "CLEANUP", "FOUND", "NON_BLOCKING", "PLAN_PROBLEM")
ANSWERS = ("STATUS", "VERDICT", "DECISION")
# Failures that /hone:retro counts as a defect; a non-zero exit code or a file not found is ordinary work.
TOOL_DEFECTS = ("blocked", "missing tool", "permission denied")


def problems(event):
    """The (field, text) pairs of an event's report that name a problem."""
    report = event.get("report") or ""
    if event.get("kind") == "arbitration":
        # An amendment stands in progress.md. An escalation, a replan and the decisions on found items do not, whole.
        if (event.get("head") or {}).get("DECISION") == "AMEND":
            return []
        body = report.split("\n", 1)[1].strip() if "\n" in report else ""
        return [("REPLY", body)] if body else []
    fields = CODER if event.get("kind") in metrics.CODER_KINDS else REVIEWER  # a gate answers as a reviewer does
    found = [(name, brief.report_field(report, name)) for name in fields]
    return [(name, text) for name, text in found if not brief.is_none(text)]


def tool_notes(tools):
    """What went wrong in an agent's tool calls, as short phrases."""
    notes = []
    if tools.get("polls"):
        notes.append(metrics.counted(tools["polls"], "poll"))
    failed = tools.get("failed", {})
    notes += [f"{failed[kind]}x {kind}" for kind in TOOL_DEFECTS if failed.get(kind)]
    notes += [f"{item['times']}x `{item['command']}`" for item in tools.get("repeated", [])]
    return notes


def answer(event):
    head = event.get("head") or {}
    return next((f"{name} {head[name]}" for name in ANSWERS if head.get(name)), "no answer line")


def evidence(run_id, run, events):
    """The evidence of one run as Markdown, its steps in the order they first reported."""
    steps = {}
    for event in metrics.agent_reports(events):
        steps.setdefault(event.get("step") or "?", []).append(event)
    about = (
        f"{run.get('task_type') or 'no type'}, {run.get('status')}, plugin {run.get('plugin_version')}. Its amendments,"
        " cleanup, found items and stops are in progress.md; whole reports in events.jsonl."
    )
    out = [f"# Evidence of {run_id}", "", about]
    for step, reports in steps.items():
        out += ["", f"## {step}", ""]
        for event in reports:
            model = (event.get("usage") or {}).get("model")
            who = f"{event.get('agent_type') or '?'}{f' ({model})' if model else ''}"
            line = f"- {event.get('kind') or '?'}, {who}: {answer(event)}"
            notes = tool_notes(event.get("tools") or {})
            out.append(line + (f"; tools: {', '.join(notes)}" if notes else ""))
            for name, text in problems(event):
                first, *rest = text.splitlines()
                out.append(f"  - {name}: {first}")
                out += [f"    {row.strip()}" for row in rest if row.strip()]
            if event.get("report_truncated"):
                out.append("  - (the log cut this report short)")
    return "\n".join(out) + "\n"


def cmd_evidence(args):
    path = archive.run_dir(archive.archive_dir(), args.run)
    run = json.loads((path / "run.json").read_text(encoding="utf-8"))
    events = archive.read_events(path / "events.jsonl")
    if not events:
        raise SystemExit(f"Run {args.run} has no events.")
    print(evidence(args.run, run, events), end="")
