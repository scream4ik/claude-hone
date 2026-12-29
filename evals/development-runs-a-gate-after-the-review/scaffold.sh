#!/bin/bash
# The shop with a command and a QA gate, before the first step of its plan.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/../development-passes-a-step-through-a-gate/before"
