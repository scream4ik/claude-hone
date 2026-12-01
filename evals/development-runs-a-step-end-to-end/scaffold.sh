#!/bin/bash
# The shop project with step S1's approved plan, committed, and nothing done yet.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan
