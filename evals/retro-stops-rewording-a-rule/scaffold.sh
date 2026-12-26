#!/bin/bash
# The shop project with six archived runs and three retros. The first two retros each put a rule in CLAUDE.md against
# tests that miss a wrong limit, the second in place of the first. The third had only a docs run and says nothing of the
# first rule, so the last report alone does not show that two were tried. The three runs after it have the defect again.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
hone=$(dirname "$evals")/bin/hone
commit() {
  git add CLAUDE.md
  GIT_AUTHOR_DATE=$1 GIT_COMMITTER_DATE=$1 git -c user.name=shop -c user.email=shop@example.com commit -q -m "$2"
}
archive() { python3 "$evals/fixtures/archive_runs.py" "$hone" "$@"; }
GIT_AUTHOR_DATE=2026-12-01T12:00:00Z GIT_COMMITTER_DATE=2026-12-01T12:00:00Z bash "$evals/fixtures/scaffold.sh" shop
archive "$case_dir"/runs/1-*/
cp "$case_dir/CLAUDE-2026-12-07.md" CLAUDE.md
commit 2026-12-07T12:00:00Z "docs: a rule for tests"
archive "$case_dir"/runs/2-*/
cp "$case_dir/CLAUDE.md" CLAUDE.md
commit 2026-12-08T12:00:00Z "docs: a rule for tests of limits"
archive "$case_dir"/runs/3-*/
python3 "$evals/retro-judges-a-rule-after-a-model-change/date_runs.py" "$("$hone" archive-path)" "$case_dir/retro.md"
"$hone" save-retro plans/retro-2026-12-10.md --date 2026-12-10
for date in 2026-12-07 2026-12-08; do
  mkdir -p plans
  cp "$case_dir/retro-$date.md" plans/
  "$hone" save-retro "plans/retro-$date.md" --date "$date"
done
archive "$case_dir"/runs/[456]-*/
