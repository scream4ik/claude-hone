#!/bin/bash
# The shop project, committed, with an earlier task's run in plans/ that is not finished: S1 is done, S2 is coding.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop -- earlier-run earlier-run-unfinished
