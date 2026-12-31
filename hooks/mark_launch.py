#!/usr/bin/env python3
"""PreToolUse hook on Agent, Task and SendMessage: when the orchestrator of /hone:development launches a sub-agent of a
step, set the step's status in plans/progress.md: `coding`, `review`, `arbitration` or that of a gate. A launch sent
twice is refused, and one of a step that has to wait for the user's answer about another.

An orchestrator that sets the status itself forgets it now and then, most often for the first steps, right after it
wrote the table: the step then reads `pending` while its coder works, and a session that resumes the run would start
the step again. The launch message says what the status is, so the hook reads it there (the messages are those of
hooks/log_subagent.py). It runs before the launch, not after it: an agent in the foreground returns only when it is
done. The first launch of a run creates the file.

The hook also counts the fix rounds, for the same reason: a coder sent off after a review that requested changes starts
one. It tells the orchestrator which one it is, so that the limit holds.

An orchestrator now and then sends one launch a second time, seconds after the first: two agents then do the same work,
two coders in the same files. The hook refuses the second one while the first is at work. It refuses the first coder of
a step in the same way while a question to the user is open that the step has to wait for (lib/hone/stops.py), and the
coder of an extra step when nothing says what the step is: the plan does not hold it, so the message has to. Claude
Code shows the reason of a refusal to the user in red, after the word "Error", so the reason says first that nothing is
broken; given as JSON, it comes without the path of this script. The hook has no other say in a launch: otherwise it
prints nothing but the number of a fix round. It always exits 0, also on an error, which goes to hone's error log,
where `hone doctor` reports it. Standard library only.
"""

import json
import os
import sys
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import archive, brief, errlog, plandoc, record, stops, transcript  # noqa: E402  (lib/ is on the path only from here)
from log_subagent import (  # noqa: E402  (beside this script, which Python puts on the path)
    ANY_STEP,
    EXTRA_STEP,
    named_task,
    pipeline_agents,
    says_what_to_do,
)

TWIN = (
    "Nothing is broken. The agent that this same message started a moment ago ({agent}) is still at work, so hone did "
    "not launch a second one. Wait for its report."
)
WAITS = (
    "Nothing is broken. hone did not launch {step}: it waits for the user's answer about {stopped} ({why}). Go on with "
    "the steps that `hone progress` names. If the user has answered, record `ANSWER: <step> | <the answer>` first."
)

NO_TEXT = (
    "Nothing is broken. hone did not launch {step}, because the message does not say what to do. The plan does not hold "
    "an extra step, so its coder knows only what your message says. Send it again with the step's Do, Writes and Done "
    "when under the first line."
)


ROUND = "hone counted fix round {number} of {limit} for step {step}."
LAST_ROUND = " It is the last one: if the next review still has blocking issues, stop and ask the user (section 4)."
PAST_LIMIT = (
    "hone counted fix round {number} for step {step}, past the limit of {limit}: right only when the user has allowed it"
    " (section 4)."
)


def say_round(step, number):
    """Tell the orchestrator that the launch started fix round NUMBER of STEP; nothing for 0, a launch that starts none."""
    if number:
        said = PAST_LIMIT if number > record.FIX_ROUNDS else ROUND + LAST_ROUND * (number == record.FIX_ROUNDS)
        text = said.format(number=number, limit=record.FIX_ROUNDS, step=step)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}))


def unknown(plans, step, message):
    """What to say when STEP is an extra step and neither MESSAGE nor the run says what it is; else ""."""
    if not EXTRA_STEP.fullmatch(step) or says_what_to_do(message):
        return ""
    events = [event for event in archive.read_events(plans / "events.jsonl") if event.get("step") == step]
    place = brief.Place(plans, step, events, [])
    return "" if place.block or place.row or place.extra else NO_TEXT.format(step=step)


def held(project, plans, step):
    """What to say when STEP has not started yet and has to wait for the user's answer about another; else ""."""
    lines = plandoc.read_lines(plans / "progress.md")
    if not any(line.startswith("|") and "blocked" in line for line in lines):
        return ""
    run = stops.Run(plans, lines, brief.load_packages(project))
    why = run.why_waits(step) if run.status.get(step, "pending") == "pending" else ""
    return WAITS.format(step=step, stopped=", ".join(run.open), why=why) if why else ""


def refuse(reason):
    said = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}
    print(json.dumps({"hookSpecificOutput": said}))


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
    found = named_task(message)
    agent_kind = pipeline_agents(project).get(tool_input.get("subagent_type"))
    if tool_input.get("prompt") and (found or agent_kind):
        agent = transcript.running_twin(data.get("transcript_path") or "", message)
        if agent:
            refuse(TWIN.format(agent=agent))
            return
    if found:
        kind, step = found
        if step:  # found items for the arbiter name none
            why = held(project, plans, step) if kind == "implement" else ""
            if not why and kind == "implement" and tool_input.get("prompt"):
                why = unknown(plans, step, message)
            if why:
                refuse(why)
                return
            say_round(step, record.launched(plans, kind, step))
        return
    # A launch in words of its own: the agent says what it does, the first step named is the one meant. A message to a
    # running agent may be only a question, so in other words than the skill's it changes nothing.
    step = ANY_STEP.search(message)
    if agent_kind and step:
        name = step.group(1).rstrip(".,:;")
        say_round(name, record.launched(plans, agent_kind, name, known_only=True))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # an error must never stop a launch
        errlog.record("hook mark_launch", error)
    sys.exit(0)
