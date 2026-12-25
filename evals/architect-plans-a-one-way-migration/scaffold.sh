#!/bin/bash
# The shop project with migrations that only go forward, committed, with no plan.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop migrations-one-way
