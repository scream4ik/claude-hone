"""The project's hone configuration: .claude/hone.json, with every default filled in.

{
  "packages": [
    {"name": "api", "path": "services/api", "skill": "api",
     "coder": "hone:coder", "reviewer": "hone:code-reviewer",
     "checks": {"tests": "...", "lint": "..."}}
  ],
  "storage": "local",
  "meter": false
}

`skill`, `coder`, `reviewer` and `checks` are optional; `storage` is `local` (default) or `branch`; `meter` (default
false) shows each coder, reviewer and arbiter of a run what its turns cost, after every tool call (hooks/meter.py).

A project without the file works too: it is one package, the whole repository, with the default agents, no skill, no
checks and local storage. /hone:init writes the file when the project needs more.
Standard library only.
"""

import json
from pathlib import Path

from hone import storage

DEFAULT_CODER = "hone:coder"
DEFAULT_REVIEWER = "hone:code-reviewer"
ARBITER = "hone:plan-arbiter"
STORAGES = ("local", "branch")
PACKAGE_KEYS = ("name", "path", "skill", "coder", "reviewer", "checks")


class ConfigError(ValueError):
    """The configuration is invalid; the message says how to fix it."""


def config_path(root):
    return Path(root) / ".claude" / "hone.json"


def defaults(root):
    """The configuration of a project without .claude/hone.json: the whole repository as one package."""
    try:
        name = storage.repo_name(root)
    except storage.GitError:
        name = Path(root).resolve().name
    package = {"name": name, "path": ".", "skill": None, "coder": DEFAULT_CODER, "reviewer": DEFAULT_REVIEWER}
    return {"packages": [package | {"checks": {}}], "storage": "local", "meter": False}


def load(root):
    """The configuration of the project at ROOT: its .claude/hone.json with defaults filled in, or the defaults."""
    path = config_path(root)
    if not path.exists():
        return defaults(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must hold a JSON object with 'packages'.")

    problems = []
    storage = data.get("storage", "local")
    if storage not in STORAGES:
        problems.append(f"storage must be one of {', '.join(STORAGES)}, not {storage!r}")
    meter = data.get("meter", False)
    if not isinstance(meter, bool):
        problems.append(f"meter must be true or false, not {meter!r}")
    unknown = sorted(set(data) - {"packages", "storage", "meter"})
    if unknown:
        problems.append(f"unknown keys: {', '.join(unknown)}")

    packages, names = [], set()
    raw = data.get("packages")
    if not isinstance(raw, list) or not raw:
        problems.append("packages must be a non-empty list")
        raw = []
    for i, pkg in enumerate(raw):
        where = f"packages[{i}]"
        if not isinstance(pkg, dict):
            problems.append(f"{where} must be an object")
            continue
        name, rel = pkg.get("name"), pkg.get("path")
        if not isinstance(name, str) or not name:
            problems.append(f"{where}.name is required")
        elif name in names:
            problems.append(f"{where}.name {name!r} is used twice")
        names.add(name)
        if not isinstance(rel, str) or not rel:
            problems.append(f"{where}.path is required (use \".\" for the repository root)")
        elif not (Path(root) / rel).is_dir():
            problems.append(f"{where}.path {rel!r} is not a directory of the project")
        unknown = sorted(set(pkg) - set(PACKAGE_KEYS))
        if unknown:
            problems.append(f"{where} has unknown keys: {', '.join(unknown)}")
        checks = pkg.get("checks", {})
        if not isinstance(checks, dict) or not all(isinstance(v, str) for v in checks.values()):
            problems.append(f"{where}.checks must map names to command strings")
            checks = {}
        for key in ("skill", "coder", "reviewer"):
            if key in pkg and not (isinstance(pkg[key], str) and pkg[key]):
                problems.append(f"{where}.{key} must be a non-empty string")
        packages.append(
            {
                "name": name,
                "path": rel,
                "skill": pkg.get("skill"),
                "coder": pkg.get("coder") or DEFAULT_CODER,
                "reviewer": pkg.get("reviewer") or DEFAULT_REVIEWER,
                "checks": checks,
            }
        )
    if problems:
        raise ConfigError(f"{path}:\n  - " + "\n  - ".join(problems))
    return {"packages": packages, "storage": storage, "meter": meter}


def pipeline_agents(root):
    """The agent types a /hone:development run launches: each package's coder and reviewer, and the arbiter."""
    try:
        packages = load(root)["packages"]
    except ConfigError:
        packages = []
    named = {pkg[key] for pkg in packages for key in ("coder", "reviewer")}
    return named | {DEFAULT_CODER, DEFAULT_REVIEWER, ARBITER}


def project_agents(root):
    """Agents and skills the configuration names that the project itself must provide, with whether it does."""
    cfg = load(root)
    found = {}
    for pkg in cfg["packages"]:
        for key in ("coder", "reviewer"):
            agent = pkg[key]
            if ":" not in agent:  # a plugin agent carries its plugin's prefix
                found[f"agent {agent}"] = (Path(root) / ".claude" / "agents" / f"{agent}.md").exists()
        if pkg["skill"]:
            found[f"skill {pkg['skill']}"] = (Path(root) / ".claude" / "skills" / pkg["skill"] / "SKILL.md").exists()
    return found
