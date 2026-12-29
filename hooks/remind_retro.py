#!/usr/bin/env python3
"""UserPromptSubmit hook: when the user starts a new task, remind them of an audit and a retro that are due.

The Stop hook (log_session.py) shows the same reminder after a run, under the orchestrator's long report, where it is
easily missed. At the start of a task the user is at the screen and about to choose what to do next. A task starts with
`/hone:requirements`, or with `/hone:architect <task>`; without a task the architect goes on with the requirements of
one that has started. Claude Code shows the "systemMessage" to the user, and the model does not see it.

The hook runs at every prompt, so it looks at the prompt first and loads hone only for those two commands. It is not on
UserPromptExpansion, which could match them by name: an older Claude Code may not know that event, and one that does not
know an event may leave out the whole hooks file.

The hook never fails: it always exits 0. An error goes to hone's error log instead, where `hone doctor` reports it.
Standard library only.
"""

import json
import os
import re
import sys

NEW_TASK = re.compile(r"\s*/hone:(?:requirements\b|architect\s+\S)")


def main():
    data = json.load(sys.stdin)
    if not NEW_TASK.match(data.get("prompt") or ""):
        return
    from hone import archive

    if reminder := archive.due_reminder(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()):
        print(json.dumps({"systemMessage": f"hone: {reminder}"}))


if __name__ == "__main__":
    LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
    if LIB not in sys.path:
        sys.path.insert(0, LIB)
    try:
        main()
    except (Exception, SystemExit) as error:  # a reminder must never stop a task
        from hone import errlog

        errlog.record("hook remind_retro", error)
    sys.exit(0)
