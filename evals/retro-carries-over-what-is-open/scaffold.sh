#!/bin/bash
# The shop project with five archived runs, those of retro-judges-a-rule-after-a-model-change. The first two are covered
# by a retro whose report has no Open list: of its four proposals one was applied, one rejected and two got no answer,
# and it leaves the user two tasks, of which one (the Makefile) is done. The other three runs came after it.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
hone=$(dirname "$evals")/bin/hone
source_case=$evals/retro-judges-a-rule-after-a-model-change
commit() {
  GIT_AUTHOR_DATE=$1 GIT_COMMITTER_DATE=$1 git -c user.name=shop -c user.email=shop@example.com commit -q -m "$2"
}
GIT_AUTHOR_DATE=2026-12-01T12:00:00Z GIT_COMMITTER_DATE=2026-12-01T12:00:00Z bash "$evals/fixtures/scaffold.sh" shop
python3 "$evals/fixtures/archive_runs.py" "$hone" "$source_case"/runs/[12]-*/
python3 "$source_case/date_runs.py" "$("$hone" archive-path)" "$case_dir/retro.md"
"$hone" save-retro plans/retro-2026-12-10.md --date 2026-12-10
cp "$case_dir/CLAUDE.md" CLAUDE.md
git add CLAUDE.md
commit 2026-12-10T12:00:00Z "docs: apply R-1 of retro 2026-12-10"
cp "$case_dir/before/Makefile" Makefile
git add Makefile
commit 2026-12-11T12:00:00Z "build: make test"
python3 "$evals/fixtures/archive_runs.py" "$hone" "$source_case"/runs/[345]-*/
