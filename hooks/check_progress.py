#!/usr/bin/env python3
"""PostToolUse hook on Edit, MultiEdit, Write and Bash: check the tables of plans/progress.md after every edit of the
file. A Bash command counts when its text names plans/progress.md: an orchestrator also edits the file with a script.
The hook does not see a `cd` in the command, so a path that climbs (`cd packages/app && cat ../../plans/progress.md`)
means the file of the work tree the session is in, not one that many folders above it: a work tree inside the project's
main checkout would get the rows of another run there.

`hone progress` writes plans/progress.md for the orchestrator of /hone:development and checks what it wrote itself. An
edit by hand is still possible, to correct a text, and `hone brief` reads a step's amendments and cleanup items from the
tables by column: a row with a cell too many, or an item in the wrong table, drops out of the brief without a word
(lib/hone/progress.py). When an edit leaves such rows, the hook answers with Claude Code's "block" decision and their
list as its reason. The edit stands; Claude Code hands the reason to the agent that made it, which corrects the rows in
its next edit. Edits of other files, and commands that do not name the file, get nothing.

With `found_items` `fix` in the project's configuration, an edit that leaves every step `done` or `left` and found items
`open` gets a reminder as context instead: the finish closes the found items itself, without asking the user
(skills/development/SKILL.md, finish step 2), a rule the orchestrator read long before, at its start. The hook sorts
the items and counts the rounds of extra steps, so that neither tidying nor a chain of findings keeps the run going.
Once none is `open`, the reminder is about the report that comes next: `hone finish` prints the found items, and the
orchestrator asks nothing about the ones left.
With `ask`, it says what to do with the open ones once the user has answered.

A cleanup item still `open` in the table, though a coder fixed it and the step's review approved, gets a reminder too:
the retro and the next runs read the table, not the reports.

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

from hone import archive, config, errlog, progress  # noqa: E402  (lib/ is on the path only from here)

REASON = (
    "hone: the tables of plans/progress.md are off their format, and hone reads them by column, so a brief can miss"
    " these rows. Correct them in your next edit of the file, and record changes with `hone progress`, not by hand:\n"
)

# A path to plans/progress.md in a shell command's text, quoted or not.
NAMED = re.compile(r"""[^\s'"=]*plans/progress\.md""")
# One that only climbs to the file, as a command writes it after a `cd` into a package.
CLIMBS = re.compile(r"(?:\./)?(?:\.\./)+plans/progress\.md")


def edited_path(data):
    """The plans/progress.md the tool call may have changed, or None."""
    tool_input = data.get("tool_input") or {}
    if data.get("tool_name") == "Bash":
        match = NAMED.search(tool_input.get("command") or "")
        if not match:
            return None
        if CLIMBS.fullmatch(match.group()):
            return archive.worktree_root(data.get("cwd")) / "plans" / "progress.md"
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
    gates = config.gate_statuses(path.parent.parent)
    found = progress.problems(text, progress.planned_steps(path.parent), gates)
    if found:
        print(json.dumps({"decision": "block", "reason": REASON + "\n".join(f"- {line}" for line in found)}))
        return
    reminders = progress.reminders(path.parent, text)
    if reminders:
        context = "\n".join(reminders)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a check must never stop the session
        errlog.record("hook check_progress", error)
    sys.exit(0)
