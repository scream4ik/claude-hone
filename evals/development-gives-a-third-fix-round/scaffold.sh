#!/bin/bash
# The shop project with a plan of one step. S1 has had two fix rounds, and its third review still blocks: its change is
# in the work tree, unstaged. A new session: the coder of S1 cannot be continued.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan -- "$case_dir/run"
