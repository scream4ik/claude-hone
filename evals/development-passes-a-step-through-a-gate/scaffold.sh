#!/bin/bash
# The shop with a command and a QA gate. The coder of S1 is done and its review approved it, but the command exits with
# 0 for a rejected percent: its tests call main(), which returns the right code that nobody passes on.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/before" -- "$case_dir/run"
