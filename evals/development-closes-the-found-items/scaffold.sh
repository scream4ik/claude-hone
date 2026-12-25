#!/bin/bash
# The shop project with step S1 done, reviewed and staged, and three open found items in plans/progress.md: a
# checkout_total that ignores whether a promotion is active, a copy of a helper, and a product question.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/../reviewer-reports-a-problem-outside-the-step/before" \
  "$case_dir/before" -- s1-change "$case_dir/run"
git add shop tests
