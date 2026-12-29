#!/bin/bash
# A small Android app, with no configuration of hone.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" android-notes
