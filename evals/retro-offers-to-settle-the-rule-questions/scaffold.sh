#!/bin/bash
# The shop project with five archived runs, those of retro-judges-a-rule-after-a-model-change. A retro covers the first
# two and an audit, whose four Rule questions it leaves open. After it come the other three runs and a second audit, which
# carries the questions over and has two new ones.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
hone=$(dirname "$evals")/bin/hone
source_case=$evals/retro-judges-a-rule-after-a-model-change
GIT_AUTHOR_DATE=2026-12-01T12:00:00Z GIT_COMMITTER_DATE=2026-12-01T12:00:00Z bash "$evals/fixtures/scaffold.sh" shop
sha=$(git rev-parse --short HEAD)
audits=$("$hone" audit-dir)
for date in 2026-12-09 2026-12-12; do
  sed "s/{sha}/$sha/g" "$case_dir/audits/audit-$date.md" > "$audits/audit-$date.md"
  "$hone" audit-publish -m "audit: $date"
done
python3 "$evals/fixtures/archive_runs.py" "$hone" "$source_case"/runs/[12]-*/
python3 "$source_case/date_runs.py" "$("$hone" archive-path)" "$case_dir/retro.md"
"$hone" save-retro plans/retro-2026-12-10.md --date 2026-12-10
python3 "$evals/fixtures/archive_runs.py" "$hone" "$source_case"/runs/[345]-*/
