#!/bin/bash
# The shop project with the requirements, step S1's plan and an active 12.5% promotion, committed; S1's change on
# top, uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/before" -- "$case_dir/change"
