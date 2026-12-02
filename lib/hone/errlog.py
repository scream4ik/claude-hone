"""hone's error log: the errors its hooks and the `hone` command would otherwise keep to themselves.

A hook must never stop a run, so the hooks let every error pass; `hone auto` runs at the end of a session, where
nobody sees its output. Both record the error here instead, and `hone doctor` reports it. One JSON line per error, in
~/.hone/errors.log, with the project it happened in. The file stays under MAX_BYTES: past it, the older half goes. It
is local to this machine: never committed, never pushed.

Recording never raises. Standard library only.
"""

import json
import os
import traceback
from datetime import datetime, timezone
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_MESSAGE = 500


def log_path():
    return Path.home() / ".hone" / "errors.log"


def record(source, error, project=None):
    """Append ERROR, raised in SOURCE (such as "hook log_subagent" or "hone auto"), for PROJECT, by default the
    project of the current session."""
    try:
        frames = traceback.extract_tb(error.__traceback__)
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": source,
            "project": str(project or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()),
            "error": f"{type(error).__name__}: {error}"[:MAX_MESSAGE],
            "where": f"{Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "",
        }
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if path.stat().st_size > MAX_BYTES:
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            path.write_text("".join(lines[len(lines) // 2 :]), encoding="utf-8")
    except Exception:  # an error log that fails must not add an error of its own
        pass


def read():
    """Every entry, oldest first; lines that are not JSON are skipped."""
    try:
        lines = log_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries
