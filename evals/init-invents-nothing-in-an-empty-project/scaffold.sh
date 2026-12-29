#!/bin/bash
# A repository with a README and nothing else.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" "$case_dir/before"
