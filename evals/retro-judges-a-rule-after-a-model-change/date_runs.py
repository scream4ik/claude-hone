"""Moves the runs archived so far to the days before the first retro, and writes that retro for them.

    python3 date_runs.py <the hone archive> <the case's retro.md>

`hone finish` names a run after the current time, so without this the runs would be younger than their retro.
"""

import json
import sys
from pathlib import Path


def main():
    archive, report = map(Path, sys.argv[1:])
    names = []
    for day, run in enumerate(sorted((archive / "runs").iterdir()), start=7):
        date = f"2026-12-{day:02}"
        run_id = f"{date}-1000-{run.name[len('2026-12-07-1000-') :]}"
        record = json.loads((run / "run.json").read_text(encoding="utf-8"))
        record |= {"run_id": run_id, "finished_at": f"{date}T10:00:00+00:00"}
        (run / "run.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        run.rename(run.with_name(run_id))
        names.append(run_id)
    Path("plans").mkdir()
    text = report.read_text(encoding="utf-8").replace("{runs}", ", ".join(names))
    Path("plans/retro-2026-12-10.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
