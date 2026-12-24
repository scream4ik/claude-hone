#!/bin/bash
# Step S1 after a fix round that added the test the first review asked for. The code is correct; that the error
# names the percent still has no test, a gap the first review could have named.
# The first review's brief runs on the change before the fix, so that the second one gets the diff of the fix.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan -- s1-change "$case_dir/change"
sh "$case_dir/../../bin/hone" brief review S1 > /dev/null
cp -R "$case_dir/fix/." .
