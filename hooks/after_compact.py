#!/usr/bin/env python3
"""SessionStart hook, after a compaction: send a session that keeps notes on disk back to them.

Claude Code compacts a conversation that fills its context into a summary, which keeps the gist of the work and loses
the details its result is made of: paths, symbols, quotes, counts, verified facts. The sessions that read more than
fits keep them on disk as they go: /hone:architect and /hone:retro in notes, /hone:audit in its report. This hook
reminds them, right after the compaction, to read that file again before they go on. Claude Code adds the plain text a
SessionStart hook prints to the model's context. Other sessions get nothing.

The hook never fails: it always exits 0. An error goes to hone's error log instead, where `hone doctor` reports it.
Standard library only.
"""

import json
import os
import sys

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import errlog  # noqa: E402  (lib/ is on the path only from here)
from hone.transcript import session_kind  # noqa: E402

REMINDER = (
    "hone: this conversation was just compacted. Its summary keeps the gist of your work, not the details {details}"
)
REMINDERS = {
    "architect": (
        "the plan is made of. Before you go on, read plans/architect-notes.md and plans/requirements.md (if they exist) "
        "again, and keep appending what you find to plans/architect-notes.md."
    ),
    "retro": (
        "the report is made of. Before you go on, read plans/retro-notes.md (if it exists) again, continue with the "
        "first run it does not hold, and keep appending to it after each run."
    ),
    "audit": (
        "the report is made of. Before you go on, read this audit's report in the directory `hone audit-dir` prints "
        "(if it exists) again, continue with what it does not hold yet, and keep adding to it after each package."
    ),
}


def main():
    data = json.load(sys.stdin)
    if data.get("source") != "compact":
        return
    details = REMINDERS.get(session_kind(data.get("transcript_path") or ""))
    if details:
        print(REMINDER.format(details=details))


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a reminder must never stop the session
        errlog.record("hook after_compact", error)
    sys.exit(0)
