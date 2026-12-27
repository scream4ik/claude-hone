#!/bin/bash
# The shop project with step S1's plan, committed; S1's change on top, uncommitted. It is correct and tests every case
# of the step's Tests, but no test checks that the error names the percent.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan s1-coder-report -- s1-change "$case_dir/change"
