"""`hone issue-url`: the link that opens an issue in the hone repository with a proposal of /hone:retro.

The issue is public and the retro writes it from a project's runs, so the command refuses text that names the
project: dates and run ids, the repository's name, its branches, its files and the symbols of its code. A file or a
symbol that hone's own files name too is hone's, and may stay. What it cannot see is the project's domain told in
plain words; the retro's rule and the user, who reads the issue before submitting it, cover that. Nothing is sent
from here.

Standard library only.
"""

import json
import re
import sys
import urllib.parse
from pathlib import Path

from hone import archive

TEMPLATE = "retro-proposal.md"  # in .github/ISSUE_TEMPLATE/ of the hone repository; it labels the issue
MAX_URL = 8000  # GitHub refuses a longer link to a new issue
# What hone ships: an issue may name these files and the words they use.
PLUGIN_TEXT = ("agents", "bin", "briefs", "docs", "hooks", "lib", "skills", "templates", "README.md")
# Files that projects of a kind all have: naming one tells nothing about the project.
GENERIC_FILES = {"AGENTS.md", "CLAUDE.md", "Makefile", "README.md", "package.json", "pyproject.toml"}
OWN_LAYOUT = (".claude/hone", "plans/")  # hone's files in every project
# Names of languages, tools and services that are shaped like symbols but name no project.
GENERIC_WORDS = {
    "FastAPI", "GitHub", "GitLab", "GraphQL", "JavaScript", "MongoDB", "MySQL", "NextJS", "NodeJS", "OpenAPI",
    "PostgreSQL", "PyPI", "SQLite", "TypeScript", "WebSocket", "macOS",
}  # fmt: skip

DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:-\d{4})?\b")  # a date, or the start of a run id
PATH = re.compile(r"(?<![\w/.-])(?:[\w.-]+/)+[\w.-]+|\b[\w-]+\.[A-Za-z][A-Za-z0-9]{0,5}\b")
# snake_case, camelCase and PascalCase with two humps: the shape of a symbol, not of an English word.
SYMBOL = re.compile(
    r"\b(?:[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]*[A-Za-z0-9]|[a-z]+[A-Z][A-Za-z0-9]*|[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*)\b"
)


def runs_of_parts(paths):
    """Every run of consecutive parts of PATHS: "a/b/c.py" gives a, b, c.py, a/b, b/c.py and a/b/c.py."""
    found = set()
    for path in paths:
        parts = path.split("/")
        for i in range(len(parts)):
            for j in range(i + 1, len(parts) + 1):
                found.add("/".join(parts[i:j]))
    return found


def plugin_files():
    """The files hone ships, but this one: its own lists would count as hone's words."""
    root = archive.PLUGIN_ROOT
    for name in PLUGIN_TEXT:
        top = root / name
        for path in [top] if top.is_file() else sorted(top.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path != Path(__file__).resolve():
                yield path.relative_to(root).as_posix(), path


def plugin_vocabulary():
    """The paths hone ships, as runs of their parts, its words, and its text."""
    paths, text = [], []
    for relative, path in plugin_files():
        paths.append(relative)
        try:
            text.append(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
    joined = "\n".join(text)
    return runs_of_parts(paths), set(re.findall(r"\w+", joined)), joined


def project_traces(text, root):
    """What in TEXT names the project at ROOT, one line each: dates and run ids, then, in a git repository, its name,
    branches, files and symbols that hone's own files do not name."""
    found = [f"a date or run id: {date}" for date in dict.fromkeys(DATE.findall(text))]
    if not archive.git("rev-parse", "--show-toplevel", cwd=root):
        return found
    hone_paths, hone_words, hone_text = plugin_vocabulary()

    name = archive.git("rev-parse", "--show-toplevel", cwd=root).replace("\\", "/").rsplit("/", 1)[-1]
    if name not in hone_words and re.search(rf"(?i)(?<![\w-]){re.escape(name)}(?![\w-])", text):
        found.append(f"the repository's name: {name}")

    refs = archive.git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes", cwd=root)
    branches = {ref.split("/", 1)[1] if ref.startswith("origin/") else ref for ref in refs.splitlines()}
    for branch in sorted(branches):
        if re.search(r"[/-]", branch) and branch not in hone_text and branch in text:
            found.append(f"a branch: {branch}")

    # --recurse-submodules: the files and code of the project's git submodules name the project too.
    project_paths = runs_of_parts(archive.git("ls-files", "--recurse-submodules", cwd=root).splitlines())
    for token in dict.fromkeys(token.removeprefix("./").rstrip(".") for token in PATH.findall(text)):
        if (
            token in project_paths
            and token not in hone_paths
            and token.rsplit("/", 1)[-1] not in GENERIC_FILES
            and not token.startswith(OWN_LAYOUT)
        ):
            found.append(f"a file: {token}")

    symbols = sorted(set(SYMBOL.findall(text)) - hone_words - GENERIC_WORDS)
    if symbols:
        args = ["grep", "--recurse-submodules", "-h", "-o", "-w", "-F", "-I"] + [
            arg for symbol in symbols for arg in ("-e", symbol)
        ]
        in_code = set(archive.git(*args, cwd=root).splitlines())
        found += [f"a symbol of its code: {symbol}" for symbol in symbols if symbol in in_code]
    return found


def link(title, body):
    query = {"template": TEMPLATE, "title": title, "body": body}
    manifest = json.loads((archive.PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    return f"{manifest['repository']}/issues/new?{urllib.parse.urlencode(query, quote_via=urllib.parse.quote)}"


def cmd_issue_url(_args):
    """Print a link that opens a new issue in the hone repository, filled with the text on stdin: a first line
    "# <title>", then the body, to which hone's version is added. Refuse text that names the project."""
    lines = sys.stdin.read().strip().splitlines()
    if not lines or not lines[0].startswith("# "):
        raise SystemExit('hone issue-url reads the issue on stdin: a first line "# <title>", then its text.')
    traces = project_traces("\n".join(lines), archive.worktree_root())
    if traces:
        raise SystemExit(
            "The issue is public, and it names this project. Say these in general terms, then run hone issue-url"
            " again:\n- " + "\n- ".join(traces)
        )
    url = link(lines[0][2:].strip(), "\n".join(lines[1:]).strip() + f"\n\nhone {archive.plugin_version()}")
    if len(url) > MAX_URL:
        raise SystemExit(f"The link is {len(url)} characters, more than GitHub takes ({MAX_URL}): shorten the text.")
    print(url)
