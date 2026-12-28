"""Read a Claude Code transcript: its records, its first user message and what it cost, and of a session also the hone
skill it runs and what each of its sub-agents cost.

The hooks measure sessions and sub-agents from their transcripts on disk, because Claude Code deletes transcripts after
its cleanup period: what the hooks record is the only lasting account of what a run cost.

Standard library only.
"""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

HONE_SKILL = re.compile(r"<command-name>/hone:([\w-]+)</command-name>")
# In the message that tells an agent its background command ended.
BACKGROUND_NOTICE = "<task-notification>"
# How long a background command is taken to run: a whole test suite can need half an hour. What is longer is a machine
# that slept.
BACKGROUND_MAX_SECONDS = 3600
TWIN_SECONDS = 60  # two launches with one message this close are a slip; the real ones were 3 and 6 seconds apart
TAIL_BYTES = 2_000_000  # a session's transcript can hold 70 MB, and its last minute is at its end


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


def stamp(rec):
    try:
        return datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def tail(path):
    """The lines of the last TAIL_BYTES of a transcript; none if it is missing or unreadable."""
    try:
        with open(os.path.expanduser(path), "rb") as f:
            f.seek(max(0, os.path.getsize(f.name) - TAIL_BYTES))
            return f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []


def running_twin(path, prompt, now=None):
    """The ID of the agent that the session of the transcript at PATH launched with the same PROMPT less than
    TWIN_SECONDS ago and has not heard of since, or None. A launch that failed or was refused started no agent, and a
    later record that names the agent is its report, its failure or its stop: then the same launch is right."""
    now = now or datetime.now(timezone.utc)
    lines = tail(path)
    for at in range(len(lines) - 1, -1, -1):
        if '"async_launched"' not in lines[at]:
            continue
        try:
            rec = json.loads(lines[at])
        except ValueError:
            continue
        result, started = rec.get("toolUseResult"), stamp(rec)
        if not isinstance(result, dict) or result.get("status") != "async_launched" or not started:
            continue
        if (now - started).total_seconds() > TWIN_SECONDS:
            return None
        agent = result.get("agentId")
        if agent and result.get("prompt") == prompt and not any(agent in line for line in lines[at + 1 :]):
            return agent
    return None


def first_user_text(path):
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            text = text_of((rec.get("message") or {}).get("content"))
            if text:
                return text
    return ""


def blocks_of(rec, kind):
    content = (rec.get("message") or {}).get("content")
    return [b for b in content if isinstance(b, dict) and b.get("type") == kind] if isinstance(content, list) else []


def working_seconds(records):
    """How long an agent worked in RECORDS, its user and assistant records in order. The time from the end of a turn to
    the next message is left out: the agent waited for the user, the orchestrator or a usage limit. When that message
    says that the agent's own background command ended, the wait was for that command and counts, up to
    BACKGROUND_MAX_SECONDS."""
    seconds, latest = 0, None
    message_id, running = None, set()  # the last message of the agent, and its tool calls without a result yet
    for rec in records:
        is_message = rec.get("type") == "user" and not blocks_of(rec, "tool_result") and not rec.get("isCompactSummary")
        when = stamp(rec)
        if when:
            gap = max(0, (when - latest).total_seconds()) if latest else 0
            if is_message and not running:
                text = text_of((rec.get("message") or {}).get("content"))
                gap = min(gap, BACKGROUND_MAX_SECONDS) if BACKGROUND_NOTICE in text else 0
            seconds += gap
            latest = max(latest, when) if latest else when
        if rec.get("type") == "assistant":
            if (rec.get("message") or {}).get("id") != message_id:
                message_id, running = (rec.get("message") or {}).get("id"), set()
            running |= {block.get("id") for block in blocks_of(rec, "tool_use")}
        running -= {block.get("tool_use_id") for block in blocks_of(rec, "tool_result")}
    return round(seconds)


def usage_of(path, since=0, until=None):
    """Model, turns, tokens, largest context and working time of a transcript's records from number SINCE on and before
    number UNTIL; empty when they record none.

    input_tokens counts what was sent uncached and what was written to the cache; max_context is the largest prompt of
    one turn, cached or not. The working time comes from the messages alone: other records (an attachment queued before
    the agent started) can carry an older time."""
    messages, timed = {}, []
    for at, rec in enumerate(read_transcript(path)):
        if at < since or (until is not None and at >= until):
            continue
        if rec.get("type") in ("user", "assistant"):
            timed.append(rec)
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
        "max_context": max(
            u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            for u in usages
        ),
        "seconds": working_seconds(timed),
    }


def session_kind(path):
    """The hone skill a session runs (requirements, architect, development, ...), or "other"."""
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            match = HONE_SKILL.search(text_of((rec.get("message") or {}).get("content")))
            if match:
                return match.group(1)
    return "other"


def last_skill(path):
    """The hone skill that the user started last in a session, or "": one session may hold more than one."""
    last = ""
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            for match in HONE_SKILL.finditer(text_of((rec.get("message") or {}).get("content"))):
                last = match.group(1)
    return last


def subagent_transcripts(path):
    """The sub-agents of a session by id: Claude Code keeps them in <session>/subagents/agent-<id>.jsonl, beside the
    session's <session>.jsonl."""
    folder = Path(os.path.expanduser(path)).with_suffix("") / "subagents"
    try:
        names = sorted(p.name for p in folder.iterdir())
    except OSError:
        return {}
    return {
        name[len("agent-") : -len(".jsonl")]: folder / name
        for name in names
        if name.startswith("agent-") and name.endswith(".jsonl")
    }


PLAN_FILE = "plans/implementation-plan.md"
# The phases of an architect session: exploring until its first write of the plan, then writing the plan, the
# self-check and the user's review.
ARCHITECT_PHASES = ("exploring", "writing and checking")


def plan_written_at(path):
    """The record number where the session's first message that writes the plan (Write or Edit) starts, or None."""
    starts = {}
    for at, rec in enumerate(read_transcript(path)):
        message = rec.get("message") or {}
        if rec.get("type") != "assistant":
            continue
        key = message.get("id") or rec.get("uuid")
        starts.setdefault(key, at)
        for block in message.get("content") or []:
            if (
                isinstance(block, dict)
                and block.get("type") == "tool_use"
                and block.get("name") in ("Write", "Edit")
                and ((block.get("input") or {}).get("file_path") or "").replace("\\", "/").endswith(PLAN_FILE)
            ):
                return starts[key]
    return None


def measure_session(path, kind, previous):
    """A session's entry for sessions.json: its own cost and each sub-agent's. A sub-agent whose transcript has the
    size it had in PREVIOUS, the entry written last time, keeps its measure."""
    measured = (previous or {}).get("subagents", {})
    subagents = {}
    for agent_id, transcript in subagent_transcripts(path).items():
        size = transcript.stat().st_size
        known = measured.get(agent_id)
        subagents[agent_id] = (
            known
            if known and known.get("bytes") == size
            else {
                "bytes": size,
                "usage": usage_of(str(transcript)),
            }
        )
    entry = {
        "kind": kind,
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "transcript": path,
        "usage": usage_of(path),
        "subagents": subagents,
    }
    written = plan_written_at(path) if kind == "architect" else None
    if written is not None:
        exploring, checking = ARCHITECT_PHASES
        entry["phases"] = {exploring: usage_of(path, until=written), checking: usage_of(path, since=written)}
    return entry
