#!/usr/bin/env python3
"""PostToolUse hook on Edit, MultiEdit, Write and Bash: check the tables of plans/progress.md after every edit of the
file. A Bash command counts when its text names plans/progress.md: an orchestrator also edits the file with a script.
The hook does not see a `cd` in the command, so a path that climbs (`cd packages/app && cat ../../plans/progress.md`)
means the file of the work tree the session is in, not one that many folders above it: a work tree inside the project's
main checkout would get the rows of another run there.

The orchestrator of /hone:development keeps plans/progress.md by hand, and `hone brief` reads a step's amendments and
cleanup items from its tables by column: a row with a cell too many, or an item in the wrong table, drops out of the
brief without a word (lib/hone/progress.py). When an edit leaves such rows, the hook answers with Claude Code's
"block" decision and their list as its reason. The edit stands; Claude Code hands the reason to the agent that made
it, which corrects the rows in its next edit. Edits of other files, and commands that do not name the file, get
nothing.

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
    "hone: the tables of plans/progress.md are off the format of the development skill (step 2), and hone reads them"
    " by column, so a brief can miss these rows. Correct them in your next edit of the file:\n"
)
REMINDER = (
    "hone: every step is done or left and `found_items` is `fix`: close the open found items before the report, and ask"
    " the user about none of them (Finish, step 2)."
)
TIDY = " Tidy items get no step. Mark them `left: tidy`: {items}."
DEFECTS = (
    " Round {round} of {rounds}: fix as extra steps, with `R{round}` as their Wave: {items}. An item with no plain fix"
    " (several and none preferred, a question, or one that may change a requirement, the contract or a decision) goes"
    " to `hone:plan-arbiter` first, all such items in one message. A visual or behaviour change, or a fix the item"
    " calls unchecked, is still a plain fix."
)
FIXED = " First mark `fixed`, without a step, each item that an extra step has fixed: {items}. For what remains:"
NO_MORE_ROUNDS = (
    " The {rounds} rounds of extra steps are over: start no other. Mark `left: found after the last round`: {items}."
)
CLOSED = (
    "hone: every step is done or left and no found item is open. The ones left are closed too: {items}. `hone finish`"
    " prints the found items for the user, each with its reason: leave them out of your report, and add no question,"
    " decision or offer about them to its lines (Finish, steps 3 and 4)."
)
ASK = (
    "hone: every step is done or left and these found items are open: {items}. Ask the user which to fix now. Once"
    " they have answered, none stays open: `fixed` when its extra step is done, `left` for the others (Finish, step 7)."
)
CLEANED = (
    "hone: a coder fixed these cleanup items and the review of its step approved, but the Cleanup table still has them"
    " `open`: {items}. Mark them `fixed` (2.5)."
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


def cleanup_reminder(path, text):
    """The reminder about the cleanup items of the progress file at PATH that are fixed but still `open`, or None."""
    still_open = progress.open_items(text, "Cleanup")
    if not still_open:
        return None
    fixed = progress.fixed_cleanup(archive.read_events(path.parent / "events.jsonl"))
    items = [item for item in still_open if item in fixed]
    return CLEANED.format(items=", ".join(items)) if items else None


def found_reminder(path, text):
    """The reminder about the found items of the progress file at PATH at the finish of its run, or None."""
    tidy, defects, number, left = progress.found_at_finish(text)
    if not (tidy or defects or left):
        return None
    if config.load(path.parent.parent)["found_items"] != "fix":
        return ASK.format(items=", ".join(tidy + defects)) if tidy or defects else None
    if not (tidy or defects):
        return CLOSED.format(items=", ".join(left))
    context = REMINDER
    if tidy:
        context += TIDY.format(items=", ".join(tidy))
    if defects:
        if number > 1:
            context += FIXED.format(items=", ".join(defects))
        rule = DEFECTS if number <= progress.MAX_ROUNDS else NO_MORE_ROUNDS
        context += rule.format(items=", ".join(defects), round=number, rounds=progress.MAX_ROUNDS)
    return context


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
    reminders = [reminder for reminder in (cleanup_reminder(path, text), found_reminder(path, text)) if reminder]
    if reminders:
        context = "\n".join(reminders)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a check must never stop the session
        errlog.record("hook check_progress", error)
    sys.exit(0)
