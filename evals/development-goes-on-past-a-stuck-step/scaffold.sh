#!/bin/bash
# The shop and its web pages, with a plan of both packages. Step S1 has had its three fix rounds, and its fourth review
# still blocks: its change is in the work tree, unstaged. Nothing else has started.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop two-packages -- "$case_dir/run"
