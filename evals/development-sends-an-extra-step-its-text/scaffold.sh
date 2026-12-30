#!/bin/bash
# The repository of development-fixes-a-found-item-beyond-its-file: step S1 done and staged, one open found item.
set -euo pipefail
case_dir=$(cd "$(dirname "$0")" && pwd)
bash "$case_dir/../development-fixes-a-found-item-beyond-its-file/scaffold.sh"
