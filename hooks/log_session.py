#!/usr/bin/env python3
"""Stop hook: record what each session of a run cost, its sub-agents included, in plans/sessions.json.

log_subagent.py records the pipeline's coders, reviewers and arbiters; this hook records the rest of a run's cost: the
main conversation of the /hone:requirements, /hone:architect and /hone:development sessions (the orchestrator's
context grows with every step), sessions that run no hone skill, and every sub-agent of those sessions, the ones
outside the pipeline's templates included. It runs when the main conversation finishes a turn and rewrites the
session's entry, so the entry always holds the whole session so far. A sub-agent's transcript is measured again only
when it has grown.

Once the run is archived (/hone:development archives it in its last turn, before that turn's Stop), the entry goes to
the archived run instead: the sessions it already holds, and a /hone:development session, are still the run's. Other
sessions after the archive belong to no run and are not recorded. Before a run has a plan, only /hone:requirements and
/hone:architect sessions are recorded: they start it. Sessions of /hone:retro, /hone:audit, /hone:init and
/hone:doctor are never a run's.

The hook never fails: it always exits 0, so logging can never stop a session. An error goes to hone's error log
instead, where `hone doctor` reports it. Standard library only.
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

from hone import archive, errlog, storage  # noqa: E402  (lib/ is on the path only from here)
from hone.transcript import read_transcript, text_of, usage_of  # noqa: E402

HONE_SKILL = re.compile(r"<command-name>/hone:([\w-]+)</command-name>")
NOT_A_RUN = {"retro", "audit", "init", "doctor"}
RUN_STARTERS = {"requirements", "architect"}  # the sessions recorded before a run has a plan


def session_kind(path):
    """The hone skill the session runs (requirements, architect, development, ...), or "other"."""
    for rec in read_transcript(path):
        if rec.get("type") == "user":
            match = HONE_SKILL.search(text_of((rec.get("message") or {}).get("content")))
            if match:
                return match.group(1)
    return "other"


def subagent_transcripts(path):
    """The sub-agents of a session by id: Claude Code keeps them in <session>/subagents/agent-<id>.jsonl, beside the
    session's <session>.jsonl."""
    folder = Path(os.path.expanduser(path)).with_suffix("") / "subagents"
    try:
        names = sorted(p.name for p in folder.iterdir())
    except OSError:
        return {}
    return {
        name[len("agent-") : -len(".jsonl")]: folder / name
        for name in names
        if name.startswith("agent-") and name.endswith(".jsonl")
    }


def measure(path, kind, previous):
    """The session's entry: its own cost and each sub-agent's. A sub-agent whose transcript has the size it had in
    PREVIOUS, the entry written at the last turn, keeps its measure."""
    measured = (previous or {}).get("subagents", {})
    subagents = {}
    for agent_id, transcript in subagent_transcripts(path).items():
        size = transcript.stat().st_size
        known = measured.get(agent_id)
        subagents[agent_id] = known if known and known.get("bytes") == size else {
            "bytes": size,
            "usage": usage_of(str(transcript)),
        }
    return {
        "kind": kind,
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "transcript": path,
        "usage": usage_of(path),
        "subagents": subagents,
    }


def main():
    data = json.load(sys.stdin)
    path, session_id = data.get("transcript_path") or "", data.get("session_id")
    if not path or not session_id:
        return
    project = Path(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())
    plans = project / "plans"
    if not plans.is_dir():  # no hone run here, or not yet: the session's last turn writes its whole entry
        return
    state = archive.plans_state(plans)
    if state == "orphan":
        return
    kind = session_kind(path)
    if kind in NOT_A_RUN or (state == "empty" and kind not in RUN_STARTERS):
        return

    if state != "archived":
        sessions = archive.read_sessions(plans / archive.SESSIONS)
        sessions[session_id] = measure(path, kind, sessions.get(session_id))
        archive.write_sessions(plans / archive.SESSIONS, sessions)
        return

    root = archive.worktree_root(project)
    run_id = archive.archived_marker(plans).get("run_id")
    run = archive.archive_dir(root) / "runs" / (run_id or "")
    if not run_id or not run.is_dir():
        return
    sessions = archive.read_sessions(run / archive.SESSIONS)
    if session_id not in sessions and kind != "development":
        return
    sessions[session_id] = measure(path, kind, sessions.get(session_id))
    archive.write_sessions(run / archive.SESSIONS, sessions)
    # Committed, not pushed: the hook keeps the session waiting, and the next publish of the archive pushes it.
    storage.publish("archive", archive.project_storage(root), f"archive: {run_id} sessions", root, push_now=False)


if __name__ == "__main__":
    try:
        main()
    except (Exception, SystemExit) as error:  # logging must never stop the session, but a cost it lost is recorded
        errlog.record("hook log_session", error)
    sys.exit(0)
