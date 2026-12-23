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


def first_user_text(path):
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            text = text_of((rec.get("message") or {}).get("content"))
            if text:
                return text
    return ""


def usage_of(path, since=0, until=None):
    """Model, turns, tokens, largest context and wall time of a transcript's records from number SINCE on and before
    number UNTIL; empty when they record none.

    input_tokens counts what was sent uncached and what was written to the cache; max_context is the largest prompt of
    one turn, cached or not. Wall time runs from the first message to the last: other records (an attachment queued
    before the agent started) can carry an older time."""
    messages, stamps = {}, []
    for at, rec in enumerate(read_transcript(path)):
        if at < since or (until is not None and at >= until):
            continue
        when = stamp(rec) if rec.get("type") in ("user", "assistant") else None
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
        "max_context": max(
            u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            for u in usages
        ),
        "seconds": round((max(stamps) - min(stamps)).total_seconds()) if stamps else 0,
    }


def session_kind(path):
    """The hone skill a session runs (requirements, architect, development, ...), or "other"."""
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            match = HONE_SKILL.search(text_of((rec.get("message") or {}).get("content")))
            if match:
                return match.group(1)
    return "other"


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
