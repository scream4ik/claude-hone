#!/usr/bin/env python3
"""PostToolUse hook on Edit, MultiEdit and Write: check the tables of plans/progress.md after every edit of the file.

The orchestrator of /hone:development keeps plans/progress.md by hand, and `hone brief` reads a step's amendments and
cleanup items from its tables by column: a row with a cell too many, or an item in the wrong table, drops out of the
brief without a word (lib/hone/progress.py). When an edit leaves such rows, the hook answers with Claude Code's
"block" decision and their list as its reason. The edit stands; Claude Code hands the reason to the agent that made
it, which corrects the rows in its next edit. Edits of other files get nothing.

The hook never fails: it always exits 0. An error goes to hone's error log instead, where `hone doctor` reports it.
Standard library only.
"""

import json
import os
import sys
from pathlib import Path

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import errlog, progress  # noqa: E402  (lib/ is on the path only from here)

REASON = (
    "hone: the tables of plans/progress.md are off the format of the development skill (step 2), and hone reads them"
    " by column, so a brief can miss these rows. Correct them in your next edit of the file:\n"
)


def main():
    data = json.load(sys.stdin)
    path = Path((data.get("tool_input") or {}).get("file_path") or "")
    if path.name != "progress.md" or path.parent.name != "plans":
        return
    if not path.is_absolute():
        path = Path(data.get("cwd") or os.getcwd()) / path
    found = progress.problems(path.read_text(encoding="utf-8"))
    if found:
        print(json.dumps({"decision": "block", "reason": REASON + "\n".join(f"- {line}" for line in found)}))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a check must never stop the session
        errlog.record("hook check_progress", error)
    sys.exit(0)
