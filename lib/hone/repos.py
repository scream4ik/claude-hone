"""The git repositories of a project: the main one and the git submodules its packages may live in.

hone keeps every path relative to the main repository: plans, Writes, reports and briefs name
`packages/vendored/src/app.py`, also when `packages/vendored` is a git submodule. git does not: in the main repository
`git diff` shows a changed submodule as one entry, `git ls-files --others` lists none of its new files, and
`git add packages/vendored/src/app.py` fails ("Pathspec is in submodule"). This module finds the repository that owns a
path and runs git there, with the path made relative to it, so the rest of hone and its agents can keep main-repository
paths.

A submodule inside a submodule is not supported: a package there is refused with a message that says so.

Standard library only.
"""

import os
import subprocess
from pathlib import Path


class NestedSubmodule(ValueError):
    """A package lives in a submodule of a submodule; the message says which."""


def git(*args, cwd=None, env=None):
    """git's output, stripped, or "" when the command fails."""
    result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def run(*args, cwd=None, stdin=None):
    """The completed git command, failed or not, with the text STDIN as its input."""
    return subprocess.run(["git", *args], cwd=cwd, input=stdin, capture_output=True, text=True, check=False)


def main_root(cwd=None):
    """The work tree of the main repository at CWD: the top of the superprojects when CWD is inside a submodule, so a
    command or a hook run there still finds the run's plans/ and the project's configuration. None outside git."""
    top = git("rev-parse", "--show-toplevel", cwd=cwd)
    if not top:
        return None
    while True:
        above = git("rev-parse", "--show-superproject-working-tree", cwd=top)
        if not above:
            return Path(top)
        top = above


def _declared(root):
    """The submodule paths that ROOT's .gitmodules declares, relative to ROOT, in its order."""
    if not (Path(root) / ".gitmodules").is_file():
        return []
    out = git("config", "--file", ".gitmodules", "--get-regexp", r"^submodule\..*\.path$", cwd=root)
    return [line.split(" ", 1)[1].strip().strip("/") for line in out.splitlines() if " " in line]


def initialised(root, path):
    """Whether the submodule at PATH (relative to ROOT) is checked out: a work tree of its own."""
    folder = Path(root) / path
    if not (folder / ".git").exists():
        return False
    # Compared as paths: on Windows git prints C:/x/y, and Path gives C:\x\y.
    top = git("rev-parse", "--show-toplevel", cwd=folder)
    return bool(top) and Path(top).resolve() == folder.resolve()


def submodules(root):
    """The submodules of the main repository at ROOT that are checked out, relative to ROOT."""
    return [path for path in _declared(root) if initialised(root, path)]


def uninitialised(root):
    """The submodules that ROOT's .gitmodules declares but that are not checked out."""
    return [path for path in _declared(root) if not initialised(root, path)]


def _norm(path):
    path = os.path.normpath(str(path)).replace("\\", "/")
    return "" if path == "." else path


def _inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def owner(root, path, subs=None):
    """The submodule that owns PATH (relative to ROOT) and PATH relative to it: ("packages/vendored", "src/app.py"),
    or ("", PATH) for a path of the main repository. A path of the submodule's own folder gives ("<folder>", ".")."""
    path = _norm(path)
    for sub in sorted(subs if subs is not None else _declared(root), key=len, reverse=True):
        if _inside(path, sub):
            return sub, _norm(path[len(sub) + 1 :]) or "."
    return "", path or "."


def git_root(root, path):
    """The repository of a package at PATH: "." for the main one, else the submodule's path. NestedSubmodule when the
    package lies in a submodule of that submodule."""
    sub, inner = owner(root, path)
    if sub:
        nested = [n for n in _declared(Path(root) / sub) if _inside(_norm(inner), n)]
        if nested:
            raise NestedSubmodule(
                f"{_norm(path)} lies in {sub}/{nested[0]}, a submodule of the submodule {sub}: hone supports one level"
                " of submodules. Make the package's folder a submodule of the main repository, or a package of it."
            )
    return sub or "."


def repositories(root):
    """The main repository ("") and each checked-out submodule, as paths relative to ROOT."""
    return ["", *submodules(root)]


def _prefixed(sub, lines):
    return [f"{sub}/{line}" if sub else line for line in lines if line]


def changes(root, mode="unstaged"):
    """The work in the main repository at ROOT and in each checked-out submodule, as paths relative to ROOT.

    unstaged: changed but unstaged files, and untracked ones (the work of the steps running now);
    staged: the staged files;
    all: every line of `git status --porcelain` in each repository, its path made relative to ROOT. In the main
    repository this keeps the line of a submodule whose checkout differs from its recorded commit."""
    subs = submodules(root)
    out = []
    for sub in ["", *subs]:
        cwd = Path(root) / sub if sub else Path(root)
        if mode == "all":
            # Not git(): its stripping would cut the leading space of the first line's status.
            for line in run("status", "--porcelain", "--untracked-files=all", cwd=cwd).stdout.splitlines():
                status, path = line[:3], line[3:]
                if sub:
                    quote = '"' if path.startswith('"') else ""
                    path = f"{quote}{sub}/{path[len(quote) :]}"
                out.append(status + path)
            continue
        if mode == "staged":
            names = git("diff", "--cached", "--name-only", cwd=cwd).splitlines()
        else:
            names = git("diff", "--name-only", cwd=cwd).splitlines()
            names += git("ls-files", "--others", "--exclude-standard", cwd=cwd).splitlines()
        if not sub:
            # The main repository names a changed submodule as one entry; its files come from its own repository.
            names = [name for name in names if name.rstrip("/") not in subs]
        out += _prefixed(sub, names)
    return list(dict.fromkeys(out))


def ignored(root, paths):
    """Those of PATHS (relative to ROOT) that git ignores and does not track, whether they exist or not, each with the
    rule that hides it: {path: (ignore file, line number, pattern)}. A path outside ROOT is left out."""
    subs = submodules(root)
    groups = {}
    for path in paths:
        sub, inner = owner(root, path, subs)
        if inner != "." and not inner.startswith("../") and not os.path.isabs(inner):
            groups.setdefault(sub, {})[inner] = path
    out = {}
    for sub, inner in groups.items():
        cwd = Path(root) / sub if sub else Path(root)
        fields = run("check-ignore", "-v", "-z", "--stdin", cwd=cwd, stdin="\0".join(inner)).stdout.split("\0")
        for source, line, pattern, path in zip(*[iter(fields)] * 4):
            if not pattern.startswith("!"):  # the rule that takes a path back out of the ignored ones
                source = f"{sub}/{source}" if sub and not os.path.isabs(source) else source
                out[inner[path]] = (source, line, pattern)
    return out


def stage(root, paths):
    """`git add` each of PATHS (relative to ROOT) in the repository that owns it. The list of failures, one line each,
    empty when every path was staged."""
    subs = submodules(root)
    groups = {}
    for path in paths:
        sub, inner = owner(root, path, subs)
        groups.setdefault(sub, []).append(inner)
    failures = []
    for sub, inner in groups.items():
        cwd = Path(root) / sub if sub else Path(root)
        result = run("add", "--", *inner, cwd=cwd)
        if result.returncode:
            where = f"in the submodule {sub}" if sub else "in the main repository"
            failures.append(f"git add {where} failed: {(result.stderr or result.stdout).strip()}")
    return failures
