#!/bin/sh
# Runs a hone Python file with this system's Python 3, passing every argument on.
#
# macOS and Linux have python3. On Windows, where Claude Code runs hooks and its Bash tool in Git Bash, python3 is often
# missing or a Microsoft Store stub that does not run Python, and Python 3 is `python` or the `py` launcher: there each
# name is tried until one really runs Python 3.
#
# Python runs in UTF-8 mode, so that the hook input, hone's output and every file it opens are UTF-8 on every platform.
# Without it, Python on Windows reads and writes pipes in the system code page, such as cp1252, which holds neither "→"
# in a retro report nor most non-Latin letters in a path.

export PYTHONUTF8=1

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
