#!/bin/bash
# The shop project, committed, with nothing in plans/: a fresh session before any task.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop
