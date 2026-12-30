"""Shared by the tests: the plugin's paths, temporary homes and repositories, and running the hone command.

Run every test from the repository root with: python3 tests/run.py
"""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, encoding="utf-8").stdout


def git_version():
    out = subprocess.run(["git", "--version"], capture_output=True, encoding="utf-8", check=False).stdout
    digits = [int(part) for part in out.split()[2].split(".")[:2] if part.isdigit()]
    return tuple(digits)


# `git worktree add --orphan`, which branch storage needs for a new store, came in git 2.42.
needs_orphan_worktrees = unittest.skipIf(git_version() < (2, 42), "branch storage needs git 2.42 or newer")
posix_only = unittest.skipIf(os.name == "nt", "POSIX only")


def run_hook(script, payload, env=None):
    """Run a hook of the plugin as hooks/hooks.json does, through hooks/python.sh, with PAYLOAD on stdin."""
    launcher = (ROOT / "hooks" / "python.sh").as_posix()
    command = [shutil.which("sh") or "sh", launcher, (ROOT / "hooks" / script).as_posix()]
    # Claude Code sends UTF-8 JSON with non-ASCII characters as they are, not as \u escapes.
    stdin = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return subprocess.run(command, input=stdin, capture_output=True, encoding="utf-8", env=env, check=False)


def refusal(result):
    """The reason with which the hook of RESULT, a run_hook, refused the call as JSON; None when it let the call through."""
    if not result.stdout:
        return None
    said = json.loads(result.stdout)["hookSpecificOutput"]
    assert (said["hookEventName"], said["permissionDecision"]) == ("PreToolUse", "deny"), said
    return said["permissionDecisionReason"]


def _make_writable(func, path, _error):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove_tree(path):
    """Delete a folder, git repositories included: on Windows git's object files are read-only."""
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_make_writable)
    else:
        shutil.rmtree(path, onerror=_make_writable)


class TempHomeCase(unittest.TestCase):
    """A test with a home directory of its own, so hone's stores land in a temporary folder, and a git with no user
    or system configuration, so the user's settings (commit signing, hooks) cannot change what the tests see."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.home = self.tmp / "home"
        self.home.mkdir()
        empty_config = self.tmp / "gitconfig"
        empty_config.write_text("", encoding="utf-8")
        changes = {
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "GIT_CONFIG_GLOBAL": str(empty_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            **GIT_IDENTITY,
        }
        self._saved = {key: os.environ.get(key) for key in changes}
        os.environ.update(changes)

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        remove_tree(self.tmp)

    def make_repo(self, name="shop"):
        repo = self.tmp / name
        repo.mkdir()
        git("init", "-q", "-b", "main", cwd=repo)
        (repo / "README.md").write_text("# test\n", encoding="utf-8")
        git("add", "-A", cwd=repo)
        git("commit", "-q", "-m", "init", cwd=repo)
        return repo

    def make_origin(self, repo):
        bare = self.tmp / f"{repo.name}-origin.git"
        git("init", "-q", "--bare", str(bare), cwd=self.tmp)
        git("remote", "add", "origin", str(bare), cwd=repo)
        git("push", "-q", "-u", "origin", "main", cwd=repo)
        return bare

    def write_run(self, repo, title="add notes", task_type="feature", events=()):
        """A finished run in REPO/plans: plan, progress with every step done, and the given events, stamped with the
        plan's hash as the SubagentStop hook stamps them."""
        plans = repo / "plans"
        plans.mkdir(exist_ok=True)
        (plans / "implementation-plan.md").write_text(
            f"# Implementation Plan: {title}\n\n- Type: {task_type}\n\n"
            "| Step | Agent / skill |\n|------|---------------|\n| S1 | `hone:coder` / —; review: `hone:code-reviewer` |\n",
            encoding="utf-8",
        )
        (plans / "progress.md").write_text(
            "| Step | Status | Fix rounds |\n|------|--------|------------|\n| S1 | done | 0 |\n", encoding="utf-8"
        )
        sha = hashlib.sha256((plans / "implementation-plan.md").read_bytes()).hexdigest()[:12]
        lines = [json.dumps({**event, "plan_sha": sha}) + "\n" for event in events]
        (plans / "events.jsonl").write_text("".join(lines), encoding="utf-8")
        return plans

    def hone(self, *args, cwd, stdin=None, env=None):
        """Run the hone command the way Claude Code does: through sh and bin/hone."""
        command = [shutil.which("sh") or "sh", (ROOT / "bin" / "hone").as_posix(), *args]
        return subprocess.run(
            command,
            cwd=cwd,
            input=stdin,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, **(env or {})},
            check=False,
        )
