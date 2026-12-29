#!/bin/bash
# The Vue shop, configured for hone, with a package that has no skill.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" vue-shop
