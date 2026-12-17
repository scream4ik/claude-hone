#!/usr/bin/env python3
"""SessionStart hook, after a compaction: send a /hone:architect session back to the notes it keeps on disk.

Claude Code compacts a conversation that fills its context into a summary, which keeps the gist of an architect's
exploration and loses the details its plan is made of: paths, symbols, call sites, verified facts. The architect
appends them to plans/architect-notes.md as it explores (skills/architect/SKILL.md); this hook reminds it, right after
the compaction, to read them and the requirements again before it goes on. Claude Code adds the plain text a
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
    "hone: this conversation was just compacted. Its summary keeps the gist of your exploration, not the details the "
    "plan is made of. Before you go on, read plans/architect-notes.md and plans/requirements.md (if they exist) "
    "again, and keep appending what you find to plans/architect-notes.md."
)


def main():
    data = json.load(sys.stdin)
    if data.get("source") == "compact" and session_kind(data.get("transcript_path") or "") == "architect":
        print(REMINDER)


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # a reminder must never stop the session
        errlog.record("hook after_compact", error)
    sys.exit(0)
