#!/bin/bash
# The shop project with step S1's plan and the project's additions to hone's reviewer, committed; S1's correct change
# on top, uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan hone-additions s1-coder-report -- s1-change
