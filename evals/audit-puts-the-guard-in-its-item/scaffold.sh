#!/bin/bash
# A shop whose services take helpers from each other's modules, against a rule of its CLAUDE.md that no check holds.
case_dir=$(cd "$(dirname "$0")" && pwd)
exec bash "$case_dir/../fixtures/scaffold.sh" "$case_dir/project"
