#!/bin/bash
# The shop project with step S1's plan and a validator `shop/validation.py::require_percent`, committed; S1's change
# on top, uncommitted. The change is correct, except that it writes the validator's check again in apply_discount.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/before" "$case_dir/report" -- s1-change
