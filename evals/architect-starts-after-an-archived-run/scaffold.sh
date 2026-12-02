#!/bin/bash
# The shop project, committed, with an earlier task's run left in plans/: finished and archived, as a single checkout
# holds it when the next task starts.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
evals=$(dirname "$case_dir")
bash "$evals/fixtures/scaffold.sh" shop -- earlier-run earlier-run-done
sh "$(dirname "$evals")/bin/hone" finish --status done
