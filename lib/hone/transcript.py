"""Read a Claude Code transcript: its records, its first user message and what it cost.

The hooks measure sessions and sub-agents from their transcripts on disk, because Claude Code deletes transcripts after
its cleanup period: what the hooks record is the only lasting account of what a run cost.

Standard library only.
"""

import json
import os
from datetime import datetime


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


def usage_of(path):
    """Model, turns, tokens, largest context and wall time of a transcript; empty when it records none.

    input_tokens counts what was sent uncached and what was written to the cache; max_context is the largest prompt of
    one turn, cached or not."""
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
        "max_context": max(
            u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            for u in usages
        ),
        "seconds": round((max(stamps) - min(stamps)).total_seconds()) if stamps else 0,
    }
