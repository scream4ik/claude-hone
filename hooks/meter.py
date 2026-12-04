#!/usr/bin/env python3
"""PostToolUse hook: after every tool call, show a coder, reviewer or arbiter of a run what its turns cost.

A sub-agent pays for each turn with its whole context: every turn sends the conversation again. Most of a run's tokens
go to turns that each read a few thousand characters while the context holds a hundred thousand tokens. The agent
cannot see that. This hook adds one line to the result of each of its tool calls, read from its transcript:

    hone meter: turn 12, context 84k tokens, 0.9M tokens read so far. Every turn sends the whole context again.

It describes and does not prescribe: how to work with it is the agent's call. It runs only with `"meter": true` in
.claude/hone.json, only while plans/ holds a plan, and only for the sub-agents a run launches (each package's coder
and reviewer, and the arbiter); the main conversation and ad hoc agents never see it.

The hook never fails: it always exits 0 and prints nothing on an error, which goes to hone's error log instead, where
`hone doctor` reports it. Standard library only.
"""

import json
import os
import sys

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import config, errlog  # noqa: E402  (lib/ is on the path only from here)
from hone.transcript import usage_of  # noqa: E402


def subagent_transcript(data):
    """The sub-agent's own transcript: transcript_path names the main session's, the sub-agent's sits beside it."""
    session = os.path.splitext(data.get("transcript_path") or "")[0]
    return os.path.join(session, "subagents", f"agent-{data['agent_id']}.jsonl")


def tokens(count):
    return f"{count / 1e6:.1f}M" if count >= 1e6 else f"{round(count / 1000)}k"


def meter_line(usage):
    return (
        f"hone meter: turn {usage['turns']}, context {tokens(usage['max_context'])} tokens, "
        f"{tokens(usage['cache_read_tokens'] + usage['input_tokens'])} tokens read so far. "
        "Every turn sends the whole context again."
    )


def main():
    data = json.load(sys.stdin)
    if not data.get("agent_id") or not data.get("transcript_path"):
        return  # the main conversation
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    if not os.path.isfile(os.path.join(project, "plans", "implementation-plan.md")):
        return
    try:
        if not config.load(project)["meter"]:
            return
    except config.ConfigError:
        return
    if data.get("agent_type") not in config.pipeline_agents(project):
        return
    usage = usage_of(subagent_transcript(data))
    if not usage:
        return
    output = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": meter_line(usage)}}
    print(json.dumps(output))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # the meter must never stop an agent
        errlog.record("hook meter", error)
    sys.exit(0)
