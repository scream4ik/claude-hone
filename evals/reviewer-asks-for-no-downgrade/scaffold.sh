#!/bin/bash
# The shop project with migrations that only go forward and step S1's plan, committed; S1's correct migration on top,
# uncommitted.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop migrations-one-way "$case_dir/before" -- "$case_dir/change"
