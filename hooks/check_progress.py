#!/usr/bin/env python3
"""PostToolUse hook on Edit, MultiEdit, Write and Bash: check the tables of plans/progress.md after every edit of the
file. A Bash command counts when its text names plans/progress.md: an orchestrator also edits the file with a script.

The orchestrator of /hone:development keeps plans/progress.md by hand, and `hone brief` reads a step's amendments and
cleanup items from its tables by column: a row with a cell too many, or an item in the wrong table, drops out of the
brief without a word (lib/hone/progress.py). When an edit leaves such rows, the hook answers with Claude Code's
"block" decision and their list as its reason. The edit stands; Claude Code hands the reason to the agent that made
it, which corrects the rows in its next edit. Edits of other files, and commands that do not name the file, get
nothing.

With `found_items` `fix` in the project's configuration, an edit that leaves every step `done` and found items `open`
gets a reminder as context instead: the finish closes the found items itself, without asking the user
(skills/development/SKILL.md, finish step 2), a rule the orchestrator read long before, at its start. The hook sorts
the items and counts the rounds of extra steps, so that neither tidying nor a chain of findings keeps the run going.

The hook never fails: it always exits 0. An error goes to hone's error log instead, where `hone doctor` reports it.
Standard library only.
"""

import json
import os
import re
import sys
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import config, errlog, progress  # noqa: E402  (lib/ is on the path only from here)

REASON = (
    "hone: the tables of plans/progress.md are off the format of the development skill (step 2), and hone reads them"
    " by column, so a brief can miss these rows. Correct them in your next edit of the file:\n"
)
REMINDER = (
    "hone: every step is done and `found_items` is `fix`: close the open found items before the report, and ask the"
    " user about none of them (Finish, step 2)."
)
TIDY = " Tidy items get no step. Mark them `left: tidy`: {items}."
DEFECTS = (
    " Round {round} of {rounds}: fix as extra steps, with `R{round}` as their Wave: {items}. An item with no plain fix"
    " (several and none preferred, a question, or one that may change a requirement, the contract or a decision) goes"
    " to `hone:plan-arbiter` first, all such items in one message. A visual or behaviour change, or a fix the item"
    " calls unchecked, is still a plain fix."
)
NO_MORE_ROUNDS = (
    " The {rounds} rounds of extra steps are over: start no other. Mark `left: found after the last round`: {items}."
)


# A path to plans/progress.md in a shell command's text, quoted or not.
NAMED = re.compile(r"""[^\s'"=]*plans/progress\.md""")


def edited_path(data):
    """The plans/progress.md the tool call may have changed, or None."""
    tool_input = data.get("tool_input") or {}
    if data.get("tool_name") == "Bash":
        match = NAMED.search(tool_input.get("command") or "")
        if not match:
            return None
        path = Path(match.group()).expanduser()
    else:
        path = Path(tool_input.get("file_path") or "")
    return path if path.name == "progress.md" and path.parent.name == "plans" else None


def main():
    data = json.load(sys.stdin)
    path = edited_path(data)
    if path is None:
        return
    if not path.is_absolute():
        path = Path(data.get("cwd") or os.getcwd()) / path
    if not path.is_file():
        return
    text = path.read_text(encoding="utf-8")
    found = progress.problems(text)
    if found:
        print(json.dumps({"decision": "block", "reason": REASON + "\n".join(f"- {line}" for line in found)}))
        return
    tidy, defects, number = progress.found_to_close(text)
    if (tidy or defects) and config.load(path.parent.parent)["found_items"] == "fix":
        context = REMINDER
        if tidy:
            context += TIDY.format(items=", ".join(tidy))
        if defects:
            rule = DEFECTS if number <= progress.MAX_ROUNDS else NO_MORE_ROUNDS
            context += rule.format(items=", ".join(defects), round=number, rounds=progress.MAX_ROUNDS)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a check must never stop the session
        errlog.record("hook check_progress", error)
    sys.exit(0)
