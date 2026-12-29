#!/bin/bash
# The shop project at the end of round 2 of its found items: two defects of shop/basket.py are fixed and staged, one by
# one, and two are open: the next one there (F-3), and one in shop/promotions.py (F-4).
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/../reviewer-reports-a-problem-outside-the-step/before" \
  found-chain/before -- s1-change found-chain/run
git add shop tests
