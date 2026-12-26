#!/bin/bash
# The shop project with step S1 done, reviewed and staged, and the extra step X1 stopped after its second fix round: its
# rejected edits, one of them a new file, are unstaged. A new session: the coder of X1 cannot be continued.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/../reviewer-reports-a-problem-outside-the-step/before" \
  "$case_dir/../development-closes-the-found-items/before" -- s1-change
git add shop tests
cp -R "$case_dir/run/." .
