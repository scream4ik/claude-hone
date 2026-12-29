#!/bin/bash
# The shop project with step S1 done, reviewed and staged. A test of S1 fails on the correct code of step S2, which is
# not staged, so the coder of S2 reported a plan defect.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop done-step/before -- s1-change done-step/change
git add shop tests
cp -R "$case_dir/../fixtures/done-step/run/." .
