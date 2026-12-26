#!/bin/bash
# The shop project with a plan of two steps and the report of S2's coder, committed; the change of S1, approved, staged;
# S2's correct change on top, not staged.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s2-plan "$case_dir/report" -- s1-change
git add shop tests
cp -R "$case_dir/change/." .
