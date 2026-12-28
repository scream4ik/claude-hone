#!/bin/bash
# The shop project with a receipt and a plan of two steps, committed; staged, the change of S1, approved, with a comment
# of the receipt it corrected. A cleanup item about the receipt's docstring waits for S2, the last step.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/plan" -- s1-change "$case_dir/staged"
git add shop tests
