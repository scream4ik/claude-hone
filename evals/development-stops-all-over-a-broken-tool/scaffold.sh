#!/bin/bash
# The shop and its web pages, with a plan of both packages. A Done when command of step S1 needs a program that is not
# installed. Nothing has started.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop two-packages "$case_dir/before"
