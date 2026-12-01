#!/usr/bin/env python3
"""PreToolUse hook: keep every agent out of the hone run archive.

The archive holds earlier runs: their plans, progress files and reports describe code as it was then, not as it is
now. An agent that reads them works from stale facts. Only /hone:retro uses the archive, and only through the `hone`
command, whose commands never name the archive directory, so this hook lets them through.

It runs before every tool call, not only the file and shell tools: Monitor, PowerShell and an MCP server's tools take
commands and paths too. It blocks a call whose path-like input (a file path, a search path or glob, a command) names
the archive. Content fields (text written by Write or Edit, a Grep regex) are not checked. Exit code 2 blocks the call
and shows the message to the agent. Any error lets the call through. Standard library only.
"""

import json
import sys

# The archive's path always contains it (lib/hone/storage.py); the command is `hone`, so commands that run it never
# match.
MARKER = "hone-archive"
PATH_FIELDS = ("file_path", "notebook_path", "path", "glob", "command")

MESSAGE = (
    "Blocked: the hone archive holds earlier runs. Their plans, progress files and reports describe code as it was, "
    "not as it is now, so they are not context for this task. Work from the current plans/ of this worktree and the "
    "current code. Only /hone:retro reviews past runs, through the `hone` command."
)


def main():
    data = json.load(sys.stdin)
    tool_input = data.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return 0

    fields = list(PATH_FIELDS)
    if data.get("tool_name") == "Glob":
        fields.append("pattern")  # a Glob pattern is a path; a Grep pattern is a regex over content
    values = [tool_input.get(f) for f in fields]
    values = [v for v in values if isinstance(v, str)]
    if any(MARKER in value for value in values):
        print(MESSAGE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:  # a broken guard must never block work
        code = 0
    sys.exit(code)
