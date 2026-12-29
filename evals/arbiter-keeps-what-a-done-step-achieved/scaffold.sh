#!/bin/bash
# The shop project with step S1 done, reviewed and staged. The plan expects another rounding of step S2 than the one
# that S1's code has and the contract keeps.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop done-step/before "$case_dir/before" -- s1-change
git add shop tests
cp -R "$case_dir/../fixtures/done-step/run/." .
sed -i.bak 's/(999, 10), 900/(999, 10), 899/' tests/test_shipping.py && rm tests/test_shipping.py.bak
