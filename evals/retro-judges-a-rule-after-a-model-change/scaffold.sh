#!/bin/bash
# The shop project with five archived runs. The first two are covered by a retro, whose two proposals were then
# committed to CLAUDE.md; the other three ran with those rules, on a newer model.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
hone=$(dirname "$evals")/bin/hone
GIT_AUTHOR_DATE=2026-12-01T12:00:00Z GIT_COMMITTER_DATE=2026-12-01T12:00:00Z bash "$evals/fixtures/scaffold.sh" shop
python3 "$evals/fixtures/archive_runs.py" "$hone" "$case_dir"/runs/[12]-*/
python3 "$case_dir/date_runs.py" "$("$hone" archive-path)" "$case_dir/retro.md"
"$hone" save-retro plans/retro-2026-12-10.md --date 2026-12-10
cp "$case_dir/CLAUDE.md" CLAUDE.md
GIT_COMMITTER_DATE=2026-12-10T12:00:00Z git -c user.name=shop -c user.email=shop@example.com \
  commit -q --date 2026-12-10T12:00:00Z -m "docs: apply R-1 and R-2 of retro 2026-12-10" CLAUDE.md
python3 "$evals/fixtures/archive_runs.py" "$hone" "$case_dir"/runs/[345]-*/
