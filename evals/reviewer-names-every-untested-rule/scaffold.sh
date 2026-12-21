#!/bin/bash
# The shop project with step S1's plan, committed; S1's change on top, uncommitted, with two rules of the step that no
# test can catch: 101 has no test (the coder says so), and no test checks that the error names the percent.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/report" -- s1-change "$case_dir/change"
