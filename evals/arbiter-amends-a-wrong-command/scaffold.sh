#!/bin/bash
# The shop project with step S1's plan, whose Done when runs pytest, committed; S1's change on top, uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/plan" -- s1-change
