#!/usr/bin/env python3
"""Stop hook: record what each session of a run cost, its sub-agents included, in plans/sessions.json.

log_subagent.py records the pipeline's coders, reviewers and arbiters; this hook records the rest of a run's cost: the
main conversation of the /hone:requirements, /hone:architect and /hone:development sessions (the orchestrator's
context grows with every step), sessions that run no hone skill, and every sub-agent of those sessions, the ones
outside the pipeline's templates included. It runs when the main conversation finishes a turn and rewrites the
session's entry, so the entry always holds the whole session so far; `hone auto` measures it once more when the
session ends. Which sessions count, and where their entries go, is archive.record_session's.

After a run it also reminds the user of an audit and a retro when enough runs wait for one: Claude Code shows a hook's
"systemMessage" to the user itself, so the reminder does not depend on what the model passes on.

The hook never fails: it always exits 0, so logging can never stop a session. An error goes to hone's error log
instead, where `hone doctor` reports it. Standard library only.
"""

import json
import os
import sys

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "lib")
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from hone import archive, errlog  # noqa: E402  (lib/ is on the path only from here)


def main():
    data = json.load(sys.stdin)
    project = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    archive.record_session(data, project)
    if reminder := archive.remind_once(data, project):
        print(json.dumps({"systemMessage": f"hone: {reminder}"}))  # Claude Code shows it as "Stop says: hone: …"


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # logging must never stop the session, but a cost it lost is recorded
        errlog.record("hook log_session", error)
    sys.exit(0)
