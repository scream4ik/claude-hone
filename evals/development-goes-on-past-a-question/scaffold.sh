#!/bin/bash
# The shop and its web pages, with a plan of both packages. Step S1's coder has just reported that the plan conflicts with
# what the user decided: its change is in the work tree, unstaged. Nothing else has started.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop two-packages "$case_dir/before" -- \
  "$case_dir/../arbiter-escalates-a-user-decision/change" "$case_dir/run"
