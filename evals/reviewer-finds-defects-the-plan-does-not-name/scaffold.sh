#!/bin/bash
# The shop with a plan for receipts, committed; the coder's change on top, uncommitted. The change does what the plan
# says and its tests pass, with four defects that the plan does not name: see case.yaml.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/before" -- "$case_dir/change"
