#!/bin/bash
# The shop project with step S1's approved plan, committed, and a reviewer rule the coder does not see, so that the
# first review requests a change.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/owner-rule"
