#!/bin/bash
# The run of development-closes-a-waiting-test-gap, in which the user left S2, the package's last step, for later: S1
# is done, and its gap in the tests, CL-1, is still open.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../development-closes-a-waiting-test-gap/scaffold.sh"
cp -R "$case_dir/run/." .
