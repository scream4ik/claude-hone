#!/usr/bin/env python3
"""PreToolUse hook on Agent, Task and SendMessage: when the orchestrator of /hone:development launches a sub-agent of a
step, set the step's status in plans/progress.md: `coding`, `review` or `arbitration`. A launch sent twice is refused, and
one of a step that has to wait for the user's answer about another.

An orchestrator that sets the status itself forgets it now and then, most often for the first steps, right after it
wrote the table: the step then reads `pending` while its coder works, and a session that resumes the run would start
the step again. The launch message says what the status is, so the hook reads it there (the messages are those of
hooks/log_subagent.py). It runs before the launch, not after it: an agent in the foreground returns only when it is
done. The first launch of a run creates the file.

An orchestrator now and then sends one launch a second time, seconds after the first: two agents then do the same work,
two coders in the same files. The hook refuses the second one while the first is at work, by exit code 2 with the
reason on stderr. It refuses the first coder of a step in the same way while a question to the user is open that the
step has to wait for (lib/hone/stops.py). It has no other say in a launch: otherwise it prints nothing and exits 0, also on an error, which
goes to hone's error log, where `hone doctor` reports it. Standard library only.
"""

import json
import os
import sys
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import brief, errlog, plandoc, record, stops, transcript  # noqa: E402  (lib/ is on the path only from here)
from log_subagent import ANY_STEP, TASK_PATTERNS, pipeline_agents  # noqa: E402  (beside this script, which Python puts on the path)

TWIN = (
    "Not launched: you sent this same message a moment ago, and the agent it started ({agent}) is still at work. "
    "Wait for its report."
)
WAITS = (
    "Not launched: {step} waits for the user's answer about {stopped} ({why}). Go on with the steps that `hone progress` "
    "names. If the user has answered, record `ANSWER: <step> | <the answer>` first."
)


def held(project, plans, step):
    """What to say when STEP has not started yet and has to wait for the user's answer about another; else ""."""
    lines = plandoc.read_lines(plans / "progress.md")
    if not any(line.startswith("|") and "blocked" in line for line in lines):
        return ""
    run = stops.Run(plans, lines, brief.load_packages(project))
    why = run.why_waits(step) if run.status.get(step, "pending") == "pending" else ""
    return WAITS.format(step=step, stopped=", ".join(run.open), why=why) if why else ""


def main():
    data = json.load(sys.stdin)
    if data.get("agent_id"):  # a sub-agent's own message
        return 0
    tool_input = data.get("tool_input") or {}
    message = tool_input.get("prompt") or tool_input.get("message")
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    plans = Path(project) / "plans"
    if not isinstance(message, str) or not (plans / "implementation-plan.md").is_file():
        return 0
    found = next(((kind, match) for kind, pattern in TASK_PATTERNS if (match := pattern.search(message))), None)
    agent_kind = pipeline_agents(project).get(tool_input.get("subagent_type"))
    if tool_input.get("prompt") and (found or agent_kind):
        agent = transcript.running_twin(data.get("transcript_path") or "", message)
        if agent:
            print(TWIN.format(agent=agent), file=sys.stderr)
            return 2
    if found:
        kind, match = found
        if match.group(1):  # found items for the arbiter name no step
            why = held(project, plans, match.group(1).rstrip(".,:;")) if kind == "implement" else ""
            if why:
                print(why, file=sys.stderr)
                return 2
            record.launched(plans, kind, match.group(1).rstrip(".,:;"))
        return 0
    # A launch in words of its own: the agent says what it does, the first step named is the one meant. A message to a
    # running agent may be only a question, so in other words than the skill's it changes nothing.
    step = ANY_STEP.search(message)
    if agent_kind and step:
        record.launched(plans, agent_kind, step.group(1).rstrip(".,:;"), known_only=True)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception as error:  # an error must never stop a launch
        errlog.record("hook mark_launch", error)
        code = 0
    sys.exit(code)
