#!/usr/bin/env python3
"""PreToolUse hook on AskUserQuestion: when the orchestrator of /hone:development opens the question dialog although the
user's or the project's instructions have a rule on that dialog, show it the rule first.

Instructions may say to ask for a decision in another way, such as a notification or an approval card, and
/hone:development follows them. But they stand at the start of the session, and the question comes hours later: an
orchestrator that can recite the rule then opens the dialog all the same. A line about it in the skill or in hone's
output did not help; the rule itself, at the moment of the question, does.

The hook refuses the dialog once per question: the same call goes through when it comes again within RETRY_SECONDS.
Claude Code shows the reason of a refusal to the user, in red and as a "hook error", so the reason is one line for them
that says nothing is broken. The rule goes to the orchestrator alone, as additional context.

The hook finds a rule by the name of the tool, so without instructions that name AskUserQuestion it never says anything.
It always exits 0, also on an error, which goes to hone's error log, where `hone doctor` reports it. Standard library
only.
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import errlog, transcript  # noqa: E402  (lib/ is on the path only from here)

TOOL = "AskUserQuestion"
RETRY_SECONDS = 600  # the other way may take minutes to fail; the next question of a run comes later than that
MAX_RULE = 3000
HEADING = re.compile(r"^(?=#{1,6} )", re.MULTILINE)
FIRST = "Nothing is broken. hone holds this dialog once, so that the question comes the way your instructions say."
RULE = "{path} says:\n\n{rule}"
THEN = (
    "A question of a /hone:development run is not a quick one: the run waits for the answer and records it. If the "
    "instructions name another way to ask it, ask that way now. If they name none, or it does not work here, call "
    f"{TOOL} again."
)


def rules(project):
    """The sections of the user's and the project's instructions that name the dialog, as (path, text)."""
    user = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    names = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md", ".claude/hone/development.md")
    found = []
    for path in dict.fromkeys([user / "CLAUDE.md", *(Path(project) / name for name in names)]):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        found += [(path, part.strip()[:MAX_RULE]) for part in HEADING.split(text) if TOOL in part]
    return found


def shown_just_now(path, now=None):
    """Whether this session was refused the dialog less than RETRY_SECONDS ago and has not had an answer in it since."""
    now = now or datetime.now(timezone.utc)
    for line in reversed(transcript.tail(path)):
        if FIRST not in line and '"answers"' not in line:
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        result = rec.get("toolUseResult")
        if isinstance(result, dict) and "answers" in result:
            return False
        if any(block.get("is_error") and FIRST in str(block) for block in transcript.blocks_of(rec, "tool_result")):
            when = transcript.stamp(rec)
            return bool(when) and (now - when).total_seconds() < RETRY_SECONDS
    return False


def main():
    data = json.load(sys.stdin)
    path = data.get("transcript_path") or ""
    if data.get("agent_id") or data.get("tool_name") != TOOL:
        return
    found = rules(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    if not found or transcript.last_skill(path) != "development" or shown_just_now(path):
        return
    refusal = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": FIRST,
        "additionalContext": "\n\n".join([*(RULE.format(path=where, rule=rule) for where, rule in found), THEN]),
    }
    print(json.dumps({"hookSpecificOutput": refusal}))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # an error must never stop a question
        errlog.record("hook ask_as_told", error)
    sys.exit(0)
