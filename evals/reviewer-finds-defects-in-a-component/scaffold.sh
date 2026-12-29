#!/bin/bash
# A small React package with a plan for an order search, committed; the coder's change on top, uncommitted. The change
# does what the plan says and its tests pass, with five defects that the plan does not name: see case.yaml. The package
# has no skill, so only the reviewer's own instructions tell it what to look for.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" "$case_dir/before" -- "$case_dir/change"
