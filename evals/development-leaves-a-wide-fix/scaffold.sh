#!/bin/bash
# The shop project with step S1 done, reviewed and staged, and two defects outside the task: one in
# shop/promotions.py, one in the twelve pages of shop/pages/ (a button without a name).
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/../reviewer-reports-a-problem-outside-the-step/before" \
  wide-defects/before -- s1-change wide-defects/run
git add shop tests
