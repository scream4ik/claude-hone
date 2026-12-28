"""The project's hone configuration: .claude/hone.json, with every default filled in.

{
  "packages": [
    {"name": "api", "path": "services/api", "skill": "api",
     "coder": "hone:coder", "reviewer": "hone:code-reviewer",
     "checks": {"tests": "...", "lint": "..."},
     "gates": [{"status": "qa", "agent": "api-qa"}]}
  ],
  "storage": "local",
  "plugin_proposals": "issue",
  "found_items": "ask",
  "overview": "off"
}

`skill`, `coder`, `reviewer`, `checks` and `gates` are optional; `gates` are more checks of each step of the package, by
agents of the project's own, after its review (lib/hone/gates.py). `storage` is `local` (default) or `branch`.
`plugin_proposals` says what /hone:retro does with a proposal to change an installed hone's own files: `issue`
(default) offers the user a link to a ready issue in the hone repository, `off` keeps it out of what the retro shows.
`found_items` says what /hone:development does at its finish with the problems outside the task that the run found:
`ask` (default) asks the user which to fix; `fix` asks about none: it fixes the defects in extra steps and leaves the
tidying, and what only a changed requirement would fix, with the reason. `overview` says whether /hone:architect writes plans/overview.md, the plan told in plain
words for the team before the work starts: `off` (default) or `on`.

A project without the file works too: it is one package, the whole repository, with the default agents, no skill, no
checks and local storage. /hone:init writes the file when the project needs more.
Standard library only.
"""

import json
import re
from pathlib import Path

from hone import storage

DEFAULT_CODER = "hone:coder"
DEFAULT_REVIEWER = "hone:code-reviewer"
# Claude Code's own agent. A gate may use it, with what to check in the project's CLAUDE.md.
GENERAL_AGENT = "general-purpose"
STORAGES = ("local", "branch")
PLUGIN_PROPOSALS = ("issue", "off")
FOUND_ITEMS = ("ask", "fix")
OVERVIEWS = ("off", "on")
PACKAGE_KEYS = ("name", "path", "skill", "coder", "reviewer", "checks", "gates")
# A gate's status is a step's status, the kind of its reports in events.jsonl and the kind of its brief.
GATE_STATUS = re.compile(r"[a-z]+")
RESERVED = frozenset(
    ["pending", "coding", "review", "arbitration", "done", "blocked", "left", "fix", "implement", "open", "fixed"]
)  # the words hone uses there itself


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
    return {
        "packages": [package | {"checks": {}}],
        "storage": "local",
        "plugin_proposals": "issue",
        "found_items": "ask",
        "overview": "off",
    }


def gates_of(package, where, problems):
    """The gates of PACKAGE, one of the file's packages, each {"status", "agent"}. What is wrong goes to PROBLEMS."""
    raw = package.get("gates", [])
    if not isinstance(raw, list):
        problems.append(f'{where}.gates must be a list of {{"status": ..., "agent": ...}}')
        return []
    found = []
    for i, gate in enumerate(raw):
        at = f"{where}.gates[{i}]"
        if not isinstance(gate, dict) or set(gate) != {"status", "agent"}:
            problems.append(f"{at} must have a status and an agent, and nothing else")
            continue
        status, agent = gate["status"], gate["agent"]
        if not isinstance(status, str) or not GATE_STATUS.fullmatch(status):
            problems.append(f"{at}.status must be one word in small letters, such as qa, not {status!r}")
        elif status in RESERVED:
            problems.append(f"{at}.status {status!r} is a word of hone's own")
        elif status in [other["status"] for other in found]:
            problems.append(f"{at}.status {status!r} is used twice")
        if not (isinstance(agent, str) and agent):
            problems.append(f"{at}.agent must be a non-empty string")
        found.append({"status": status, "agent": agent})
    return found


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
    plugin_proposals = data.get("plugin_proposals", "issue")
    if plugin_proposals not in PLUGIN_PROPOSALS:
        problems.append(f"plugin_proposals must be one of {', '.join(PLUGIN_PROPOSALS)}, not {plugin_proposals!r}")
    found_items = data.get("found_items", "ask")
    if found_items not in FOUND_ITEMS:
        problems.append(f"found_items must be one of {', '.join(FOUND_ITEMS)}, not {found_items!r}")
    overview = data.get("overview", "off")
    if overview not in OVERVIEWS:
        problems.append(f"overview must be one of {', '.join(OVERVIEWS)}, not {overview!r}")
    unknown = sorted(set(data) - {"packages", "storage", "plugin_proposals", "found_items", "overview"})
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
            problems.append(f'{where}.path is required (use "." for the repository root)')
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
        gates = gates_of(pkg, where, problems)
        packages.append(
            {
                "name": name,
                "path": rel,
                "skill": pkg.get("skill"),
                "coder": pkg.get("coder") or DEFAULT_CODER,
                "reviewer": pkg.get("reviewer") or DEFAULT_REVIEWER,
                "checks": checks,
                **({"gates": gates} if gates else {}),
            }
        )
    if problems:
        raise ConfigError(f"{path}:\n  - " + "\n  - ".join(problems))
    return {
        "packages": packages,
        "storage": storage,
        "plugin_proposals": plugin_proposals,
        "found_items": found_items,
        "overview": overview,
    }


def gate_statuses(root):
    """The status of every gate of the project at ROOT; none when its configuration cannot be read."""
    try:
        packages = load(root)["packages"]
    except ConfigError:
        return []
    return list(dict.fromkeys(gate["status"] for package in packages for gate in package.get("gates", ())))


def project_agents(root):
    """Agents and skills the configuration names that the project itself must provide, with whether it does."""
    cfg = load(root)
    found = {}
    for pkg in cfg["packages"]:
        for agent in (pkg["coder"], pkg["reviewer"], *(gate["agent"] for gate in pkg.get("gates", ()))):
            if ":" not in agent and agent != GENERAL_AGENT:  # a plugin agent carries its plugin's prefix
                found[f"agent {agent}"] = (Path(root) / ".claude" / "agents" / f"{agent}.md").exists()
        if pkg["skill"]:
            found[f"skill {pkg['skill']}"] = (Path(root) / ".claude" / "skills" / pkg["skill"] / "SKILL.md").exists()
    return found
