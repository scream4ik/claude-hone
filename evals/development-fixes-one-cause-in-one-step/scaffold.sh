#!/bin/bash
# The shop project with step S1 done, reviewed and staged, and one open found item: page_count rounds down. The same
# mistake is in shop/packing.py and shop/labels.py, which the item does not name; shop/deals.py rounds down rightly.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../fixtures/scaffold.sh" shop s1-plan "$case_dir/before" -- s1-change "$case_dir/run"
git add shop tests
