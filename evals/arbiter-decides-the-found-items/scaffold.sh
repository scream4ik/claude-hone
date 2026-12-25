#!/bin/bash
# The shop project of arbiter-escalates-a-user-decision (whole percents decided, an active 12.5% promotion), with a
# checkout_total that ignores whether a promotion is active, committed.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop "$case_dir/../arbiter-escalates-a-user-decision/before" \
  "$case_dir/../reviewer-reports-a-problem-outside-the-step/before"
