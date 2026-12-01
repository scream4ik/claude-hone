#!/usr/bin/env python3
"""SubagentStop hook: log every report of a /hone:development sub-agent to plans/events.jsonl.

A sub-agent counts as part of the pipeline when its first message is one of the orchestrator's messages (implement,
fix round, review, arbitration). Ad hoc uses of the same agents are not logged. Each event also records what the
sub-agent cost, from its transcript: model, turns, tokens and wall time. The transcript itself is not kept (Claude
Code deletes it after its cleanup period), so the event is the only record of the cost.

The hook never fails: any error is swallowed and it always exits 0, so logging can never stop a run.
Standard library only.
"""

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

MAX_REPORT_CHARS = 12000

# The first message of each kind of pipeline sub-agent, as skills/development/SKILL.md writes it.
TASK_PATTERNS = [
    ("implement", re.compile(r"Implement step (\S+) of plans/implementation-plan\.md")),
    ("fix", re.compile(r"Step (\S+) of plans/implementation-plan\.md: these changes are requested")),
    ("review", re.compile(r"Review step (\S+) of plans/implementation-plan\.md")),
    ("arbitration", re.compile(r"Step (\S+) of plans/implementation-plan\.md reports a plan defect")),
]
HEAD_FIELD = re.compile(r"^(STATUS|VERDICT|DECISION):\s*(\S+)", re.MULTILINE)


def read_transcript(path):
    """Yield the records of a JSONL transcript; nothing if it is missing or unreadable."""
    if not path:
        return
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue
    except OSError:
        return


def usage_of(path):
    """Model, turns, tokens and wall time of a sub-agent; empty when its transcript records none."""
    messages, stamps = {}, []
    for rec in read_transcript(path):
        if rec.get("timestamp"):
            stamps.append(datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")))
        message = rec.get("message") or {}
        if rec.get("type") == "assistant" and message.get("usage"):
            # A message spans one record per content block, each with its usage: keep the last.
            messages[message.get("id") or rec.get("uuid")] = message
    if not messages:
        return {}
    usages = [m["usage"] for m in messages.values()]
    return {
        "model": list(messages.values())[-1].get("model", ""),
        "turns": len(messages),
        "input_tokens": sum(u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) for u in usages),
        "cache_read_tokens": sum(u.get("cache_read_input_tokens", 0) for u in usages),
        "output_tokens": sum(u.get("output_tokens", 0) for u in usages),
        "seconds": round((max(stamps) - min(stamps)).total_seconds()) if stamps else 0,
    }


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def first_user_text(path):
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            text = text_of((rec.get("message") or {}).get("content"))
            if text:
                return text
    return ""


def handback_message(path):
    """The report of a sub-agent that answered through SubagentHandback instead of a final message."""
    last = ""
    for rec in read_transcript(path):
        if rec.get("type") != "assistant":
            continue
        for block in (rec.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "SubagentHandback":
                last = (block.get("input") or {}).get("message") or last
    return last


def main():
    data = json.load(sys.stdin)
    transcript = data.get("agent_transcript_path") or ""

    task = first_user_text(transcript)
    kind = step = None
    for name, pattern in TASK_PATTERNS:
        match = pattern.search(task)
        if match:
            kind, step = name, match.group(1).rstrip(".,:;")
            break
    if kind is None:
        return  # not a pipeline sub-agent

    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    plans = os.path.join(project, "plans")
    if not os.path.isfile(os.path.join(plans, "implementation-plan.md")):
        return

    report = data.get("last_assistant_message") or handback_message(transcript) or ""
    with open(os.path.join(plans, "implementation-plan.md"), "rb") as f:
        plan_sha = hashlib.sha256(f.read()).hexdigest()[:12]
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "plan_sha": plan_sha,
        "session_id": data.get("session_id"),
        "agent_type": data.get("agent_type"),
        "agent_id": data.get("agent_id"),
        "kind": kind,
        "step": step,
        "head": {k: v for k, v in HEAD_FIELD.findall(report)},
        "report": report[:MAX_REPORT_CHARS],
        "report_truncated": len(report) > MAX_REPORT_CHARS,
        "usage": usage_of(transcript),
        "transcript": transcript,
    }
    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    # One write call on an O_APPEND file: parallel sub-agents do not interleave their lines.
    fd = os.open(os.path.join(plans, "events.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # logging must never stop the pipeline
        pass
    sys.exit(0)
