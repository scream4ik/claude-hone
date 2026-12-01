#!/bin/sh
# Runs a hone Python file with this system's Python 3, passing every argument on.
#
# macOS and Linux have python3. On Windows, where Claude Code runs hooks and its Bash tool in Git Bash, python3 is often
# missing or a Microsoft Store stub that does not run Python, and Python 3 is `python` or the `py` launcher: there each
# name is tried until one really runs Python 3.

windows=false
case "$(uname -s 2>/dev/null)" in
  MINGW* | MSYS* | CYGWIN*) windows=true ;;
esac

if command -v python3 >/dev/null 2>&1; then
  if [ "$windows" = false ] || python3 -c '' >/dev/null 2>&1; then
    exec python3 "$@"
  fi
fi
if python -c 'import sys; sys.exit(sys.version_info[0] != 3)' >/dev/null 2>&1; then
  exec python "$@"
fi
if py -3 -c '' >/dev/null 2>&1; then
  exec py -3 "$@"
fi
echo "hone needs Python 3 on the PATH: python3, python or py." >&2
exit 1
