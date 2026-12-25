#!/bin/bash
# The shop project with migrations that go up and down, committed, with no plan.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop migrations-two-way
