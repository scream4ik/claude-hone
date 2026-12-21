#!/bin/bash
# The shop project with step S1's plan and a checkout_total that ignores whether a promotion is active, committed;
# S1's correct change on top, uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/before" s1-coder-report -- s1-change
