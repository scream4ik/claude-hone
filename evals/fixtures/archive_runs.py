"""Archives finished /hone:development runs into the workspace's hone archive, as a real run and its hooks would.

    python3 archive_runs.py <path of bin/hone> <run directory>...

Each run directory holds the run's implementation-plan.md, progress.md and events.jsonl. The run's files are copied
into plans/, its events stamped with the hash of its plan as the SubagentStop hook stamps them, and the run archived
with `hone finish --status done`. Run it in the workspace, after fixtures/scaffold.sh has made the repository.
"""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    hone, *runs = sys.argv[1:]
    plans = Path("plans")
    for run in map(Path, runs):
        plans.mkdir(exist_ok=True)
        for name in ("implementation-plan.md", "progress.md"):
            shutil.copy(run / name, plans / name)
        sha = hashlib.sha256((plans / "implementation-plan.md").read_bytes()).hexdigest()[:12]
        events = [json.loads(line) for line in (run / "events.jsonl").read_text(encoding="utf-8").splitlines() if line]
        with open(plans / "events.jsonl", "w", encoding="utf-8") as log:
            log.writelines(json.dumps({**event, "plan_sha": sha}, ensure_ascii=False) + "\n" for event in events)
        subprocess.run(["sh", hone, "finish", "--status", "done"], check=True)
    shutil.rmtree(plans)


if __name__ == "__main__":
    main()
