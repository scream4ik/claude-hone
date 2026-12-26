#!/bin/bash
# The shop project with step S1 done, reviewed and staged, and one open found item: checkout_total ignores whether a
# promotion is active. tests/test_till.py, which the item does not name, asserts the total the defect gives, and S1's
# Done when ends with a check that holds for S1's own files only.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/../reviewer-reports-a-problem-outside-the-step/before" \
  "$case_dir/before" -- s1-change "$case_dir/run"
git add shop tests
