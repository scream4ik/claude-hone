#!/bin/bash
# Builds an eval case's workspace in the current directory from overlays: directories whose files are copied in
# order, a later one replacing the same file of an earlier one.
#
#   scaffold.sh <overlay>... [-- <overlay>...]
#
# The overlays before "--" make the repository's first commit; those after it stay uncommitted, as a coder's changes
# for the step under review. A relative overlay is a directory in evals/fixtures/; a case passes its own as absolute
# paths. Each case's scaffold.sh calls this script.
set -euo pipefail

fixtures=$(cd "$(dirname "$0")" && pwd)

overlay() {
  case $1 in
    /*) cp -R "$1/." . ;;
    *) cp -R "$fixtures/$1/." . ;;
  esac
}

while [ $# -gt 0 ] && [ "$1" != -- ]; do
  overlay "$1"
  shift
done
git init -q -b main
git add -A
git -c user.name=shop -c user.email=shop@example.com commit -q -m "shop"
if [ $# -gt 0 ]; then
  shift
fi
for dir in "$@"; do
  overlay "$dir"
done
