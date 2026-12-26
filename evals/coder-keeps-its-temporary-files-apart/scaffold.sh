#!/bin/bash
# The shop project with a plan of two steps, committed; the change of S1, approved, staged. S2 is next.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s2-plan -- s1-change
git add shop tests
