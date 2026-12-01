#!/bin/bash
# The shop project, committed, with no plan.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop
