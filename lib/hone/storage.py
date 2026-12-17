"""Where hone keeps a project's runs and audits: outside every checkout of the code.

Two kinds of store, each a git repository so that every change has a history:
  archive  the archived /hone:development runs and the /hone:retro reports
  audit    the reports of /hone:audit

Two ways to keep them, set by `storage` in the project's .claude/hone.json:
  local    a repository of its own, without a remote: ~/.hone/<repo-key>/hone-archive and .../hone-audit.
           Nothing leaves the machine. ~/.hone/<repo-key>/repository.json records the repository's git directory,
           so that `hone doctor` can find the store again after the project moved.
  branch   a worktree of an orphan branch of the project's repository (hone-archive, hone-audit) at
           ~/<repo>-hone-archive and ~/<repo>-hone-audit, pushed to origin so that other machines get it. When
           another repository of the same name holds that path, at ~/<repo-key>-hone-archive and so on.

The repo key names the repository and hashes its git common directory, so every worktree of one repository shares
one store, and two repositories of the same name do not. The archive's path always contains "hone-archive": that is
how the guard hook recognises it.

Git never prompts: a push that needs a password fails instead of hanging. Standard library only.
"""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

KINDS = {"archive": "hone-archive", "audit": "hone-audit"}
REMOTE = "origin"
NETWORK_TIMEOUT = 15  # seconds for each git call that talks to origin
LOCAL_IDENTITY = ("-c", "user.name=hone", "-c", "user.email=hone@localhost")
REPOSITORY_FILE = "repository.json"  # in a local store's folder: the git directory of the repository it serves
# On macOS, git started from a sandbox prints a warning per call that it cannot write the developer tools' cache.
# The warning says "Operation not permitted" without being the failure, so error messages leave it out.
XCRUN_NOISE = re.compile(r"^.*couldn't create cache file '[^']*xcrun_db[^']*'.*\n?", re.MULTILINE)


class GitError(RuntimeError):
    """A git command failed."""


class PushError(GitError):
    """The commit is in place, but the branch could not be pushed."""


def git(*args, cwd=None, timeout=None, check=True):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    try:
        result = subprocess.run(
            ["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        raise GitError(f"git {args[0]} timed out after {timeout} s") from None
    if check and result.returncode:
        raise GitError(f"git {args[0]} failed: {(XCRUN_NOISE.sub('', result.stderr) or result.stdout).strip()}")
    return result


def common_dir(cwd=None):
    """The git common directory of the repository at CWD: one per repository, shared by its worktrees."""
    out = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd).stdout.strip()
    return Path(out).resolve()


def repo_name(cwd=None):
    common = common_dir(cwd)
    return common.parent.name if common.name == ".git" else common.name.removesuffix(".git")


def repo_key(cwd=None):
    return f"{repo_name(cwd)}-{hashlib.sha1(str(common_dir(cwd)).encode()).hexdigest()[:8]}"


def local_root(cwd=None):
    """The folder of the repository's local stores: ~/.hone/<repo-key>."""
    return Path.home() / ".hone" / repo_key(cwd)


def ref_exists(ref, cwd=None):
    return git("rev-parse", "--verify", "--quiet", ref, cwd=cwd, check=False).returncode == 0


# ---------------------------------------------------------------- branch storage


def find_worktree(branch, cwd=None):
    """The registered worktree of the branch, or None. Its directory may be gone."""
    path = None
    for line in git("worktree", "list", "--porcelain", cwd=cwd).stdout.splitlines():
        if line.startswith("worktree "):
            path = Path(line.removeprefix("worktree "))
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def remote_has(branch, cwd=None):
    """True or False for whether origin has the branch; None when origin cannot be reached."""
    try:
        result = git(
            "ls-remote", "--exit-code", "--heads", REMOTE, branch, cwd=cwd, timeout=NETWORK_TIMEOUT, check=False
        )
    except GitError:
        return None
    return {0: True, 2: False}.get(result.returncode)


def create_worktree(branch, path, cwd=None):
    on_remote = remote_has(branch, cwd)
    if on_remote:
        git(
            "fetch", "--quiet", REMOTE, f"+refs/heads/{branch}:refs/remotes/{REMOTE}/{branch}",
            cwd=cwd, timeout=NETWORK_TIMEOUT,
        )  # fmt: skip
    tracking = f"{REMOTE}/{branch}"
    if ref_exists(f"refs/heads/{branch}", cwd):
        git("worktree", "add", str(path), branch, cwd=cwd)
        if on_remote:  # behind origin is normal; diverged is left to publish, which rebases
            git("merge", "--ff-only", "--quiet", tracking, cwd=path, check=False)
    elif ref_exists(f"refs/remotes/{tracking}", cwd):
        git("worktree", "add", "--track", "-b", branch, str(path), tracking, cwd=cwd)
    elif on_remote is False:
        git("worktree", "add", "--orphan", "-b", branch, str(path), cwd=cwd)
    else:
        raise GitError(
            f"Cannot reach {REMOTE} to look for the {branch} branch, and there is no local copy. "
            "Creating it now could fork the history that origin holds: retry when online."
        )


def ensure_branch(branch, cwd=None):
    path = find_worktree(branch, cwd)
    if path and path.is_dir():
        return path
    if path:  # registered, but the directory was deleted
        git("worktree", "prune", cwd=cwd)
    path = Path.home() / f"{repo_name(cwd)}-{branch}"
    if path.exists():  # the store of another repository with the same name
        path = Path.home() / f"{repo_key(cwd)}-{branch}"
    create_worktree(branch, path, cwd)
    return path


def push(path, branch):
    push_args = ("push", "--quiet", "--set-upstream", REMOTE, branch)
    try:
        git(*push_args, cwd=path, timeout=NETWORK_TIMEOUT)
    except GitError as rejected:
        try:
            git("pull", "--rebase", "--quiet", REMOTE, branch, cwd=path, timeout=NETWORK_TIMEOUT)
            git(*push_args, cwd=path, timeout=NETWORK_TIMEOUT)
        except GitError:
            git("rebase", "--abort", cwd=path, check=False)
            raise PushError(str(rejected)) from None


# ---------------------------------------------------------------- local storage


def ensure_local(name, cwd=None):
    root = local_root(cwd)
    path = root / name
    if not (path / ".git").exists():
        path.mkdir(parents=True, exist_ok=True)
        git("init", "--quiet", "-b", "main", cwd=path)
    record_repository(root, cwd)
    return path


def record_repository(root, cwd=None):
    """Write down, in the store's folder ROOT, the git directory of the repository it serves. The key hashes that
    directory, so a project that moves gets a new key: the record lets `hone doctor` find the old store."""
    record = root / REPOSITORY_FILE
    text = json.dumps({"git_dir": str(common_dir(cwd))}, ensure_ascii=False) + "\n"
    try:
        if record.read_text(encoding="utf-8") == text:
            return
    except OSError:
        pass
    record.write_text(text, encoding="utf-8")


def recorded_repository(root):
    """The git directory a local store's folder ROOT records, or None when it records none."""
    try:
        git_dir = json.loads((root / REPOSITORY_FILE).read_text(encoding="utf-8")).get("git_dir")
    except (OSError, ValueError, AttributeError):
        return None
    return Path(git_dir) if isinstance(git_dir, str) and git_dir else None


# ---------------------------------------------------------------- both


def ensure(kind, storage, cwd=None):
    """The directory of the store, created when it is missing."""
    name = KINDS[kind]
    return ensure_branch(name, cwd) if storage == "branch" else ensure_local(name, cwd)


def existing(kind, storage, cwd=None):
    """The directory of the store when the store exists (checked out if it is only a branch), or None."""
    name = KINDS[kind]
    if storage == "branch":
        path = find_worktree(name, cwd)
        if path and path.is_dir():
            return path
        if ref_exists(f"refs/heads/{name}", cwd) or ref_exists(f"refs/remotes/{REMOTE}/{name}", cwd):
            return ensure_branch(name, cwd)
        return None
    path = local_root(cwd) / name
    return path if (path / ".git").exists() else None


def publish(kind, storage, message, cwd=None, push_now=True):
    """Commit everything new in the store; in branch storage also push, unless PUSH_NOW is false.

    Returns (committed, pushed). Raises GitError when the commit fails (nothing was committed), PushError when only
    the push fails."""
    path = ensure(kind, storage, cwd)
    git("add", "--all", cwd=path)
    committed = bool(git("status", "--porcelain", cwd=path).stdout.strip())
    if committed:
        identity = () if storage == "branch" else LOCAL_IDENTITY
        # --no-verify: the project's commit hooks check code, and these stores hold none.
        git(*identity, "commit", "--quiet", "--no-verify", "-m", message, cwd=path)
    # A new orphan branch has nothing to push until its first commit.
    pushed = storage == "branch" and push_now and ref_exists("HEAD", path)
    if pushed:
        push(path, KINDS[kind])
    return committed, pushed
