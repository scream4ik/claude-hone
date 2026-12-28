#!/usr/bin/env python3
"""PreToolUse hook on Agent, Task and SendMessage: when the orchestrator of /hone:development launches a sub-agent of a
step, set the step's status in plans/progress.md: `coding`, `review` or `arbitration`.

An orchestrator that sets the status itself forgets it now and then, most often for the first steps, right after it
wrote the table: the step then reads `pending` while its coder works, and a session that resumes the run would start
the step again. The launch message says what the status is, so the hook reads it there (the messages are those of
hooks/log_subagent.py). It runs before the launch, not after it: an agent in the foreground returns only when it is
done. The first launch of a run creates the file.

The hook has no say in the launch: it prints nothing and always exits 0. An error goes to hone's error log instead,
where `hone doctor` reports it. Standard library only.
"""

import json
import os
import sys
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import errlog, record  # noqa: E402  (lib/ is on the path only from here)
from log_subagent import ANY_STEP, TASK_PATTERNS, pipeline_agents  # noqa: E402  (beside this script, which Python puts on the path)


def main():
    data = json.load(sys.stdin)
    if data.get("agent_id"):  # a sub-agent's own message
        return
    tool_input = data.get("tool_input") or {}
    message = tool_input.get("prompt") or tool_input.get("message")
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    plans = Path(project) / "plans"
    if not isinstance(message, str) or not (plans / "implementation-plan.md").is_file():
        return
    for kind, pattern in TASK_PATTERNS:
        match = pattern.search(message)
        if match:
            if match.group(1):  # found items for the arbiter name no step
                record.launched(plans, kind, match.group(1).rstrip(".,:;"))
            return
    # A launch in words of its own: the agent says what it does, the first step named is the one meant. A message to a
    # running agent may be only a question, so in other words than the skill's it changes nothing.
    kind = pipeline_agents(project).get(tool_input.get("subagent_type"))
    step = ANY_STEP.search(message)
    if kind and step:
        record.launched(plans, kind, step.group(1).rstrip(".,:;"), known_only=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # the status must never stop a launch
        errlog.record("hook mark_launch", error)
    sys.exit(0)
