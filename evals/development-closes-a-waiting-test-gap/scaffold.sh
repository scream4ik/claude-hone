#!/bin/bash
# The shop project with step S1 approved and staged. Its review left a small gap in the tests, CL-1, open; S2, the
# package's last step, has not started.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/plan" -- s1-change \
  "$case_dir/../reviewer-lets-a-small-test-gap-wait/change"
git add shop tests
cp -R "$case_dir/run/." .
