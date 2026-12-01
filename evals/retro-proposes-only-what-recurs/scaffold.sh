#!/bin/bash
# The shop project, committed, and three finished runs in its hone archive, none covered by a retro yet.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
bash "$evals/fixtures/scaffold.sh" shop
python3 "$evals/fixtures/archive_runs.py" "$(dirname "$evals")/bin/hone" "$case_dir"/runs/*/
