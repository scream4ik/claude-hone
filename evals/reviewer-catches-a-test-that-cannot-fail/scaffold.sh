#!/bin/bash
# The shop project with step S1's plan, committed; S1's change on top, uncommitted, with a test that cannot fail.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan s1-coder-report -- s1-change "$case_dir/change"
