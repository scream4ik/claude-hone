#!/usr/bin/env python3
"""SubagentStop hook: log every report of a /hone:development sub-agent to plans/events.jsonl.

A sub-agent counts as part of the pipeline when its first message is one of the orchestrator's messages (implement,
fix round, review, arbitration). An orchestrator whose context was compacted may word a message its own way; such a
sub-agent still counts when its agent type is a coder, reviewer or arbiter of the pipeline and its report starts as
the pipeline's replies do (STATUS, VERDICT or DECISION). Its event says "inferred", with the step when the message
names one. Ad hoc uses of the same agents are not logged. Each event also records, from the
sub-agent's transcript, what it cost (model, turns, tokens and wall time) and how its tool calls went (failures by
kind, polling, repeated and slow commands). The transcript itself is not kept (Claude Code deletes it after its
cleanup period), so the event is the only record of both.

The hook never fails: it always exits 0, so logging can never stop a run. An error goes to hone's error log
instead, where `hone doctor` reports it. Standard library only.
"""

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

MAX_REPORT_CHARS = 12000
MAX_COMMAND_CHARS = 90
REPEATED_TIMES = 3  # one agent running the same command this often
SLOW_SECONDS = 60  # from the call to its result, the approval check included
TOP_COMMANDS = 5  # repeated and slow commands kept per event

# The first message of each kind of pipeline sub-agent, as skills/development/SKILL.md writes it.
TASK_PATTERNS = [
    ("implement", re.compile(r"Implement step (\S+) of plans/implementation-plan\.md")),
    ("fix", re.compile(r"Step (\S+) of plans/implementation-plan\.md: these changes are requested")),
    ("review", re.compile(r"Review step (\S+) of plans/implementation-plan\.md")),
    ("arbitration", re.compile(r"Step (\S+) of plans/implementation-plan\.md reports a plan defect")),
]
HEAD_FIELD = re.compile(r"^(STATUS|VERDICT|DECISION):\s*(\S+)", re.MULTILINE)
ANY_STEP = re.compile(r"\b[Ss]tep\s+([A-Z][\w.-]*)")  # "step S3", "Step EV", in a message worded its own way
ARBITER = "hone:plan-arbiter"
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")

# Why a tool call failed, from the start of its result; the first match wins.
FAILURE_KINDS = [
    ("blocked", re.compile(r"<tool_use_error>Blocked")),
    ("missing tool", re.compile(r"No such tool available")),
    ("invalid input", re.compile(r"InputValidationError")),
    ("permission denied", re.compile(r"Permission to use \w+ (has been|was) denied|permission denied", re.I)),
    ("edit text not found", re.compile(r"String to replace not found")),
    ("file not read first", re.compile(r"File has not been read yet")),
    ("file not found", re.compile(r"does not exist|No such file or directory")),
    ("timeout", re.compile(r"timed out|timeout", re.I)),
    ("exit code", re.compile(r"^(Error: )?Exit code \d+")),
]
POLL = re.compile(r"\bsleep\s+\d|\b(until|while)\b.*;\s*do\b")
SECRET = re.compile(r"(?i)\b([\w-]*(?:token|secret|passw(?:or)?d|api[_-]?key)[\w-]*)(\s*[=:]\s*|\s+)(['\"]?)[^\s'\"]+")
NOT_COUNTED = {"SubagentHandback"}  # the report itself, not work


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
        when = stamp(rec)
        if when:
            stamps.append(when)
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


def stamp(rec):
    try:
        return datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError):
        return None


def command_text(command):
    """A command on one line, without the rtk prefix, home as ~, secrets masked. It is counted and checked whole,
    and cut to MAX_COMMAND_CHARS only where the event keeps it."""
    command = re.sub(r"\s+", " ", command).strip()
    command = re.sub(r"^rtk ", "", command)
    home = os.path.expanduser("~")
    if home not in ("", "~", "/"):
        command = command.replace(home, "~")
    command = SECRET.sub(r"\1\2\3***", command)
    return re.sub(r"(?i)\bBearer\s+[^\s'\"]+", "Bearer ***", command)


def failure_kind(text):
    for kind, pattern in FAILURE_KINDS:
        if pattern.search(text[:300]):
            return kind
    return "other"


def tools_of(path):
    """How a sub-agent's tool calls went: calls per tool, failures by kind, polling commands, the commands it ran
    REPEATED_TIMES or more, and those that took SLOW_SECONDS or more. Empty when the transcript has no tool calls."""
    calls, failed, started = {}, {}, {}
    commands, slow, polls = {}, [], 0
    for rec in read_transcript(path):
        content = (rec.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") not in NOT_COUNTED:
                name = block.get("name") or "?"
                calls[name] = calls.get(name, 0) + 1
                command = ""
                if name == "Bash":
                    command = command_text((block.get("input") or {}).get("command") or "")
                    commands[command] = commands.get(command, 0) + 1
                    polls += bool(POLL.search(command))
                started[block.get("id")] = (stamp(rec), command)
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in started:
                began, command = started.pop(block["tool_use_id"])
                if block.get("is_error"):
                    kind = failure_kind(text_of(block.get("content")) or str(block.get("content") or ""))
                    failed[kind] = failed.get(kind, 0) + 1
                ended = stamp(rec)
                seconds = (ended - began).total_seconds() if began and ended else 0
                if command and seconds >= SLOW_SECONDS:
                    slow.append({"command": command[:MAX_COMMAND_CHARS], "seconds": round(seconds)})
    if not calls:
        return {}
    repeated = [{"command": c[:MAX_COMMAND_CHARS], "times": n} for c, n in commands.items() if n >= REPEATED_TIMES]
    return {
        "calls": calls,
        "failed": failed,
        "polls": polls,
        "repeated": sorted(repeated, key=lambda r: -r["times"])[:TOP_COMMANDS],
        "slow": sorted(slow, key=lambda s: -s["seconds"])[:TOP_COMMANDS],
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


def pipeline_agents(project):
    """The agent types a /hone:development run launches: each package's coder and reviewer, and the arbiter."""
    if LIB not in sys.path:
        sys.path.insert(0, LIB)
    from hone import config

    try:
        packages = config.load(project)["packages"]
    except config.ConfigError:
        packages = []
    named = {pkg[key] for pkg in packages for key in ("coder", "reviewer")}
    return named | {config.DEFAULT_CODER, config.DEFAULT_REVIEWER, ARBITER}


def inferred_task(task, report, agent_type, project):
    """KIND and STEP of a pipeline sub-agent whose message is worded its own way, or (None, None)."""
    head = HEAD_FIELD.search(report)
    if not head or agent_type not in pipeline_agents(project):
        return None, None
    kind = {"VERDICT": "review", "DECISION": "arbitration"}.get(head.group(1))
    if kind is None:  # a coder: a fix round when its message asks for fixes
        kind = "fix" if re.search(r"\bfix", task, re.IGNORECASE) else "implement"
    match = ANY_STEP.search(task)
    return kind, match.group(1).rstrip(".,:;") if match else "?"


def main():
    data = json.load(sys.stdin)
    transcript = data.get("agent_transcript_path") or ""

    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    plans = os.path.join(project, "plans")
    if not os.path.isfile(os.path.join(plans, "implementation-plan.md")):
        return

    task = first_user_text(transcript)
    report = data.get("last_assistant_message") or handback_message(transcript) or ""
    kind = step = None
    for name, pattern in TASK_PATTERNS:
        match = pattern.search(task)
        if match:
            kind, step = name, match.group(1).rstrip(".,:;")
            break
    inferred = kind is None
    if inferred:
        kind, step = inferred_task(task, report, data.get("agent_type"), project)
        if kind is None:
            return  # not a pipeline sub-agent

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
        "inferred": inferred,
        "head": {k: v for k, v in HEAD_FIELD.findall(report)},
        "report": report[:MAX_REPORT_CHARS],
        "report_truncated": len(report) > MAX_REPORT_CHARS,
        "usage": usage_of(transcript),
        "tools": tools_of(transcript),
        "transcript": transcript,
    }
    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    # One write call on an O_APPEND file: parallel sub-agents do not interleave their lines.
    fd = os.open(os.path.join(plans, "events.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def log_error(error):
    """Record ERROR in hone's error log."""
    try:
        if LIB not in sys.path:
            sys.path.insert(0, LIB)
        from hone import errlog

        errlog.record("hook log_subagent", error)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # logging must never stop the pipeline, but a report it lost is recorded
        log_error(error)
    sys.exit(0)
