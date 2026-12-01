#!/bin/bash
# The shop project with step S1's plan, committed; S1's correct change on top, uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan -- s1-change
