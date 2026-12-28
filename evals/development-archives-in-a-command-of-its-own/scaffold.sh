#!/bin/bash
# The shop project with its only step done, reviewed and staged, one tidy found item left, and an overview that lacks
# the section the finish appends.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/before" -- s1-change "$case_dir/run"
git add shop tests
