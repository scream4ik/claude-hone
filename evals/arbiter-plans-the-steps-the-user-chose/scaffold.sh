#!/bin/bash
# The repository of arbiter-escalates-a-user-decision: the shop project with the requirements, step S1's plan and an
# active 12.5% promotion, committed; S1's change on top, uncommitted. This case picks up after that escalation.
case_dir=$(cd "$(dirname "$0")" && pwd)
escalation="$case_dir/../arbiter-escalates-a-user-decision"
exec bash "$case_dir/../fixtures/scaffold.sh" shop "$escalation/before" -- "$escalation/change"
