#!/usr/bin/env python3
"""SubagentStop hook: log every report of a /hone:development sub-agent to plans/events.jsonl.

A sub-agent counts as part of the pipeline when a message it received is one of the orchestrator's messages (implement,
fix round, review, arbitration, or a gate: a check of the project's own, logged under its status, lib/hone/gates.py).
The orchestrator may send one sub-agent several (a coder continued for its fix round): each report is logged under the
last of them, with the cost and tool calls from that message on, and with its number in "task_no", so that the reports
of one agent stay apart. An orchestrator whose context was compacted may word a message its own way; such a sub-agent
still counts when its agent type is a coder, reviewer or arbiter of the pipeline and its report starts as the pipeline's
replies do (STATUS, VERDICT or DECISION). Its event says "inferred", with the step when the message names one. Ad hoc
uses of the same agents are not logged here; log_session.py counts their cost with their session. Each event also
records, from the sub-agent's transcript, what it cost (model, turns, tokens, largest context and working time) and how
its tool calls went (failures by kind, polling, repeated and slow commands, how much each tool put into the context and
which files it read most), and the version of the plugin that ran it: a run may go on after an update. The transcript
itself is not kept (Claude Code deletes it after its cleanup period), so the event is the only record of both. An event
of a run that is archived already, an extra step the user asked for after the report, goes to the archived run as well.
The coder's event of an extra step also keeps the step's text from the orchestrator's message ("step_text"), since the
plan has none, so that `hone brief` gives it to the step's reviewer and its fix rounds.

The hook never fails: it always exits 0, so logging can never stop a run. An error goes to hone's error log
instead, where `hone doctor` reports it. Standard library only.
"""

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import archive, config, errlog, metrics  # noqa: E402  (lib/ is on the path only from here)
from hone.transcript import first_user_text, read_transcript, stamp, text_of, usage_of  # noqa: E402

MAX_REPORT_CHARS = 12000
MAX_COMMAND_CHARS = 90
REPEATED_TIMES = 3  # one agent running the same command this often
SLOW_SECONDS = 60  # from the call to its result; longer than metrics.BASH_MAX_SECONDS is a wait, not a slow call
TOP_COMMANDS = 5  # repeated and slow commands kept per event
TOP_READS = 5  # files kept per event, by the characters their reads put into the context

# The orchestrator's message for each kind of pipeline sub-agent, as skills/development/SKILL.md writes it. Orchestrators
# add a note in parentheses after the step's ID, before "of plans/…" or in its place ("Step X2 (an extra step of
# plans/implementation-plan.md, section 3.7): …"): it still matches, as long as the plan is named.
STEP = r"(\S+?)(?: \([^)]*plans/implementation-plan\.md[^)]*\)| (?:\([^)]*\) )?of plans/implementation-plan\.md)"
IMPLEMENT = re.compile(rf"Implement step {STEP}")
TASK_PATTERNS = [
    ("implement", IMPLEMENT),
    ("fix", re.compile(rf"Step {STEP}: these changes are requested")),
    ("review", re.compile(rf"Review step {STEP}")),
    ("arbitration", re.compile(rf"Step {STEP} reports a plan defect")),
    ("arbitration", re.compile(r"Decide the found items\b()")),  # items outside every step, so it names none
    # A first line in other words still carries the brief command the template ends with.
    ("fix", re.compile(r"Run `hone brief fix (\S+?)[ `]")),
    ("implement", re.compile(r"Run `hone brief implement (\S+?)[ `]")),
    ("review", re.compile(r"Run `hone brief review (\S+?)[ `]")),
]
# The message for a gate, as lib/hone/gates.py writes it; the second is its command, for a first line in other words.
# Each with the places of the gate's status and of the step among its groups.
GATE_PATTERNS = [
    (re.compile(rf"Check step {STEP} at the gate `?([a-z]+)"), 2, 1),
    (re.compile(r"Run `hone brief (?!(?:implement|fix|review) )([a-z]+) (\S+?)[ `]"), 1, 2),
]
HEAD_FIELD = re.compile(r"^(STATUS|VERDICT|DECISION):\s*(\S+)", re.MULTILINE)
ANY_STEP = re.compile(r"\b[Ss]tep\s+([A-Z][\w.-]*)")  # "step S3", "Step EV", in a message worded its own way
ARBITER = "hone:plan-arbiter"
EXTRA_STEP = re.compile(r"X\d+")
# The sentences of the message about its command, which may run over a line break: "Run `hone brief implement X1` and
# follow the brief it prints. If the command fails, reply BLOCKED with its output."
BRIEF_COMMAND = re.compile(
    r"(?:\bRun\s+)?`?hone brief [^`\n]*`?"
    r"(?:(?:(?!\n\s*\n).){0,160}?\bIf\s+the\s+command\s+fails\b[^.]{0,80}?\bits\s+output\b[.\"']*|[^\n]*)",
    re.DOTALL,
)

# Why a tool call failed, from the start of its result; the first match wins.
FAILURE_KINDS = [
    ("blocked", re.compile(r"<tool_use_error>Blocked")),
    ("missing tool", re.compile(r"No such tool available")),
    ("invalid input", re.compile(r"InputValidationError")),
    ("permission denied", re.compile(r"Permission to use \w+ (has been|was) denied|permission denied", re.IGNORECASE)),
    ("edit text not found", re.compile(r"String to replace not found")),
    ("file not read first", re.compile(r"File has not been read yet")),
    ("file not found", re.compile(r"does not exist|No such file or directory")),
    ("timeout", re.compile(r"timed out|timeout", re.IGNORECASE)),
    ("exit code", re.compile(r"^(Error: )?Exit code \d+")),
]
# A shell wait: `sleep 5`, or an until or while loop whose condition runs up to its `; do`. It is looked for outside
# heredoc bodies, where a Python `while` or a prompt's "while" is text, not a wait.
POLL = re.compile(r"\bsleep\s+\d|\b(?:until|while)\b[^;\n]*(?:;|\n)\s*do\b")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.DOTALL)
SECRET = re.compile(r"(?i)\b([\w-]*(?:token|secret|passw(?:or)?d|api[_-]?key)[\w-]*)(\s*[=:]\s*|\s+)(['\"]?)[^\s'\"]+")
NOT_COUNTED = {"SubagentHandback"}  # the report itself, not work


def home_as_tilde(text):
    home = os.path.expanduser("~")
    return text.replace(home, "~") if home not in ("", "~", "/") else text


def command_text(command):
    """A command on one line, without the rtk prefix, home as ~, secrets masked. It is counted and checked whole,
    and cut to MAX_COMMAND_CHARS only where the event keeps it."""
    command = re.sub(r"\s+", " ", command).strip()
    command = re.sub(r"^rtk ", "", command)
    command = SECRET.sub(r"\1\2\3***", home_as_tilde(command))
    return re.sub(r"(?i)\bBearer\s+[^\s'\"]+", "Bearer ***", command)


def file_text(path, project):
    """A file the agent read: relative to the project when it is inside it, otherwise with home as ~; with / on every
    platform, so that the same file reads the same in every run."""
    absolute = os.path.abspath(os.path.expanduser(path or ""))
    root = os.path.abspath(project)
    if absolute == root or absolute.startswith(root + os.sep):
        return os.path.relpath(absolute, root).replace(os.sep, "/")
    return home_as_tilde(absolute).replace(os.sep, "/")


def failure_kind(text):
    for kind, pattern in FAILURE_KINDS:
        if pattern.search(text[:300]):
            return kind
    return "other"


def tools_of(path, project, since=0):
    """How a sub-agent's tool calls from record number SINCE on went: calls per tool, failures by kind, polling
    commands, the commands it ran REPEATED_TIMES or more, those that took SLOW_SECONDS or more, the characters each
    tool's results put into the context, and the TOP_READS files whose reads put in the most. Empty when the
    transcript has no tool calls."""
    calls, failed, started = {}, {}, {}
    commands, slow, waits, polls = {}, [], [], 0
    result_chars, reads = {}, {}
    for at, rec in enumerate(read_transcript(path)):
        if at < since:
            continue
        content = (rec.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") not in NOT_COUNTED:
                name = block.get("name") or "?"
                tool_input = block.get("input") or {}
                calls[name] = calls.get(name, 0) + 1
                command = ""
                if name == "Bash":
                    raw = tool_input.get("command") or ""
                    command = command_text(raw)
                    commands[command] = commands.get(command, 0) + 1
                    polls += bool(POLL.search(HEREDOC.sub("", raw)))
                read = file_text(tool_input.get("file_path"), project) if name == "Read" else ""
                started[block.get("id")] = (stamp(rec), name, command, read)
            elif block.get("type") == "tool_result" and block.get("tool_use_id") in started:
                began, name, command, read = started.pop(block["tool_use_id"])
                text = text_of(block.get("content"))
                if block.get("is_error"):
                    failed_kind = failure_kind(text or str(block.get("content") or ""))
                    failed[failed_kind] = failed.get(failed_kind, 0) + 1
                result_chars[name] = result_chars.get(name, 0) + len(text)
                if read:
                    times, chars = reads.get(read, (0, 0))
                    reads[read] = (times + 1, chars + len(text))
                ended = stamp(rec)
                seconds = (ended - began).total_seconds() if began and ended else 0
                if command and seconds >= SLOW_SECONDS:
                    # Longer than a Bash call can run: it waited for an approval or while the machine slept.
                    kept = waits if seconds > metrics.BASH_MAX_SECONDS else slow
                    kept.append({"command": command[:MAX_COMMAND_CHARS], "seconds": round(seconds)})
    if not calls:
        return {}
    repeated = [{"command": c[:MAX_COMMAND_CHARS], "times": n} for c, n in commands.items() if n >= REPEATED_TIMES]
    most_read = sorted(reads.items(), key=lambda item: -item[1][1])[:TOP_READS]
    return {
        "calls": calls,
        "failed": failed,
        "polls": polls,
        "repeated": sorted(repeated, key=lambda r: -r["times"])[:TOP_COMMANDS],
        "slow": sorted(slow, key=lambda s: -s["seconds"])[:TOP_COMMANDS],
        "waits": sorted(waits, key=lambda s: -s["seconds"]),
        "result_chars": result_chars,
        "reads": [{"file": file, "times": times, "chars": chars} for file, (times, chars) in most_read],
    }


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


def named_task(text):
    """KIND and STEP of the task that TEXT, a message of the orchestrator, gives a sub-agent; None when it gives none.
    STEP is "" for found items, which name no step."""
    for kind, pattern in TASK_PATTERNS:
        match = pattern.search(text)
        if match:
            return kind, match.group(1).rstrip(".,:;")
    for pattern, gate, step in GATE_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(gate), match.group(step).rstrip(".,:;")
    return None


def step_text(message):
    """What an orchestrator's message says under its first line, without what it says about `hone brief`: the Do,
    Writes and Done when of an extra step, which the plan does not hold."""
    return BRIEF_COMMAND.sub("", message.partition("\n")[2]).strip()


def says_what_to_do(message):
    """Whether the message that launches a step's coder says anything of its own, on its first line too."""
    return bool(re.search(r"\w", IMPLEMENT.sub("", BRIEF_COMMAND.sub("", message), count=1)))


def last_task(path):
    """KIND, STEP, number, record number and text of the last orchestrator message in a sub-agent's transcript, or
    (None, None, 0, 0, "") when it has none. The summary of a compaction quotes the messages before it, but is none."""
    found, count = (None, None, 0, 0, ""), 0
    for at, rec in enumerate(read_transcript(path)):
        if rec.get("type") != "user" or rec.get("isCompactSummary"):
            continue
        text = text_of((rec.get("message") or {}).get("content"))
        task = named_task(text)
        if task:
            count += 1
            found = (task[0], task[1] or "?", count, at, text)
    return found


def pipeline_agents(project):
    """The agent types a /hone:development run launches, each with the kind of its first task: each package's coder and
    reviewer, the agents of its gates, and the arbiter. Claude Code's general agent is not among them: it works for many
    tasks, and only the message of a gate says that it is one."""
    try:
        packages = config.load(project)["packages"]
    except config.ConfigError:
        packages = []
    agents = {config.DEFAULT_CODER: "implement", config.DEFAULT_REVIEWER: "review", ARBITER: "arbitration"}
    for package in packages:
        agents.update({package["coder"]: "implement", package["reviewer"]: "review"})
    for gate in (gate for package in packages for gate in package.get("gates", ())):
        if gate["agent"] != config.GENERAL_AGENT:
            agents.setdefault(gate["agent"], gate["status"])
    return agents


def inferred_task(task, report, agent_type, project):
    """KIND and STEP of a pipeline sub-agent whose message is worded its own way, or (None, None)."""
    head = HEAD_FIELD.search(report)
    agents = pipeline_agents(project)
    if not head or agent_type not in agents:
        return None, None
    kind = {"VERDICT": "review", "DECISION": "arbitration"}.get(head.group(1))
    if agents[agent_type] not in metrics.OWN_KINDS:  # the agent of a gate
        kind = agents[agent_type]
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

    report = data.get("last_assistant_message") or handback_message(transcript) or ""
    kind, step, task_no, since, message = last_task(transcript)
    inferred = kind is None
    if inferred:
        kind, step = inferred_task(first_user_text(transcript), report, data.get("agent_type"), project)
        if kind is None:
            return  # not a pipeline sub-agent

    with open(os.path.join(plans, "implementation-plan.md"), "rb") as f:
        plan_sha = hashlib.sha256(f.read()).hexdigest()[:12]
    record = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "plan_sha": plan_sha,
        "plugin_version": archive.plugin_version(),
        "session_id": data.get("session_id"),
        "agent_type": data.get("agent_type"),
        "agent_id": data.get("agent_id"),
        "kind": kind,
        "step": step,
        "task_no": task_no,
        "inferred": inferred,
        "head": {k: v for k, v in HEAD_FIELD.findall(report)},
        "report": report[:MAX_REPORT_CHARS],
        "report_truncated": len(report) > MAX_REPORT_CHARS,
        "usage": usage_of(transcript, since),
        "tools": tools_of(transcript, project, since),
        "transcript": transcript,
    }
    extra = step_text(message) if kind == "implement" and EXTRA_STEP.fullmatch(step or "") else ""
    if extra:  # the brief of the step's review and fix rounds reads it from here (lib/hone/brief.py)
        record["step_text"] = extra[:MAX_REPORT_CHARS]
    line = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
    # One write call on an O_APPEND file: parallel sub-agents do not interleave their lines.
    fd = os.open(os.path.join(plans, "events.jsonl"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
    archive.record_event(record, project)  # an extra step after the run was archived


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # logging must never stop the pipeline, but a report it lost is recorded
        errlog.record("hook log_subagent", error)
    sys.exit(0)
