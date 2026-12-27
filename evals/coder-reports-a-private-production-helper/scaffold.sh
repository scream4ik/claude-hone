#!/bin/bash
# The shop project with orders and a plan of one step, committed. The step needs the lines of an address, which only a
# private function of shop/orders.py builds; that file is not in the step's Writes.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" shop shop-orders "$case_dir/plan"
