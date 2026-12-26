#!/bin/bash
# The shop project with a plan of two steps, committed; staged, the change of S1 and, by mistake, one of the promotions
# data, which the whole task must leave alone. S2 is next.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/plan" -- s1-change "$case_dir/staged"
git add shop tests data
