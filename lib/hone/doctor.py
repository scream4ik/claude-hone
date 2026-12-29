"""hone doctor: checks that hone can do its work in this project, and says how to fix what it cannot.

Each check ends in OK, WARN (hone works, but something is off or will go wrong later) or FAIL (part of hone does not
work), and every WARN and FAIL comes with its fix. The doctor changes nothing: it reads the project's files, its
settings, the stores and hone's error log, and talks to origin only to see whether it can be reached (branch storage,
with a timeout).

Standard library only.
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

from hone import archive, brief, config, errlog, repos, storage

OK, WARN, FAIL = "OK", "WARN", "FAIL"
ERROR_DAYS = 14  # how far back the error log is reported
RECENT_RUNS = 10  # how many of the latest runs are checked for missing or doubled events
ORPHAN_WORKTREE_GIT = (2, 42)  # `git worktree add --orphan`, which branch storage needs to create a store
# The forms that match hone with its arguments, the documented one first; a bare "hone" matches only `hone` alone.
SANDBOX_FORMS = ("hone *", "hone:*")
PERMISSION_FORMS = ("Bash(hone *)", "Bash(hone:*)")
FIX_SETTINGS = ".claude/settings.json (shared) or .claude/settings.local.json (yours)"
PUBLISH = "`hone publish`"  # commits and pushes the stores; agents may run it, the archive guard blocks git there


class Finding(NamedTuple):
    level: str
    message: str
    fix: str = ""


def plural(count, noun):
    return f"{count} {noun}" + ("" if count == 1 else "s")


# ---------------------------------------------------------------- the checks


def check_python():
    version = ".".join(str(part) for part in sys.version_info[:3])
    if sys.version_info < (3, 9):  # noqa: UP036  hone runs on whatever Python the user has
        return [Finding(FAIL, f"Python {version}: hone needs 3.9 or newer", "install Python 3.9 or newer")]
    if not sys.flags.utf8_mode:
        return [Finding(WARN, f"Python {version} runs without UTF-8 mode", "run hone through its bin/hone launcher")]
    return [Finding(OK, f"Python {version}, UTF-8 mode")]


def git_version():
    out = storage.git("--version", check=False).stdout
    return tuple(int(part) for part in re.findall(r"\d+", out)[:2]) or (0, 0)


def check_git(root, cfg):
    version = git_version()
    shown = ".".join(str(part) for part in version)
    if cfg["storage"] != "branch" or version >= ORPHAN_WORKTREE_GIT:
        return [Finding(OK, f"git {shown}")]
    missing = [
        name
        for name in storage.KINDS.values()
        if not storage.ref_exists(f"refs/heads/{name}", root)
        and not storage.ref_exists(f"refs/remotes/{storage.REMOTE}/{name}", root)
    ]
    if missing:
        return [
            Finding(
                FAIL,
                f"git {shown} cannot create the branch store {', '.join(missing)} (`git worktree add --orphan` came in"
                " git 2.42)",
                'update git to 2.42 or newer, or set "storage": "local" in .claude/hone.json',
            )
        ]
    return [Finding(OK, f"git {shown} (older than 2.42, but the branch stores exist already)")]


def check_config(root):
    """The findings, and the configuration when it loads."""
    path = config.config_path(root)
    try:
        cfg = config.load(root)
    except config.ConfigError as error:
        return [Finding(FAIL, f"{path.relative_to(root)}: {error}", "fix the file, or run /hone:init again")], None
    findings = []
    if path.exists():
        findings.append(Finding(OK, f".claude/hone.json: {len(cfg['packages'])} packages, {cfg['storage']} storage"))
    else:
        findings.append(Finding(OK, "no .claude/hone.json: the whole repository is one package, with local storage"))
    missing_subs = repos.uninitialised(root)
    for pkg in cfg["packages"]:
        sub, _ = repos.owner(root, pkg["path"])
        if sub in missing_subs:
            findings.append(
                Finding(
                    FAIL,
                    f"package {pkg['name']}: its path {pkg['path']} lies in the git submodule {sub}, which is not"
                    " checked out",
                    f"git submodule update --init {sub}",
                )
            )
            continue
        try:
            repos.git_root(root, pkg["path"])
        except repos.NestedSubmodule as error:
            findings.append(Finding(FAIL, f"package {pkg['name']}: {error}", "move the package, as the message says"))
            continue
        if not (Path(root) / pkg["path"]).is_dir():
            findings.append(
                Finding(FAIL, f"package {pkg['name']}: its path {pkg['path']} does not exist", "fix its path")
            )
    for item, present in config.project_agents(root).items():
        kind, name = item.split(" ", 1)
        if present:
            continue
        if kind == "agent":
            findings.append(
                Finding(
                    FAIL,
                    f"agent {name}, named in .claude/hone.json, is missing: .claude/agents/{name}.md",
                    "add the agent, or name another one in .claude/hone.json",
                )
            )
        elif (Path.home() / ".claude" / "skills" / name / "SKILL.md").exists():
            findings.append(
                Finding(
                    WARN,
                    f"skill {name} is only in your own ~/.claude/skills: other people working on the project lack it",
                    f"move it to .claude/skills/{name}/",
                )
            )
        else:
            findings.append(
                Finding(
                    FAIL,
                    f"skill {name}, named in .claude/hone.json, is missing: .claude/skills/{name}/SKILL.md",
                    "add the skill, or fix its name in .claude/hone.json",
                )
            )
    return findings, cfg


# Where hone keeps what a project's coder or reviewer may have copied: its reply fields and their rules.
REPLY_SOURCES = {
    "coder": ("STATUS", "coder-reply.md", "the reply format in hone's briefs/coder-reply.md"),
    "reviewer": ("VERDICT", "review-reply.md", "PIPELINE REVIEWS in hone's agents/code-reviewer.md"),
    "gate": ("VERDICT", "gate-reply.md", "the reply format in hone's briefs/gate-reply.md"),
}


def reply_fields(head, name):
    """The fields after HEAD of the reply format in the brief file NAME (briefs/ of the plugin)."""
    try:
        text = (brief.BRIEFS / name).read_text(encoding="utf-8")
    except OSError:
        return []
    match = re.search(rf"Reply in exactly this format:\n{head}:[^\n]*\n(.*)", text, re.DOTALL)
    return re.findall(r"^([A-Z][A-Z_ ]*[A-Z]):", match.group(1), re.MULTILINE) if match else []


def check_agent_copies(root, cfg):
    """A project's coder, reviewer or gate that copies hone's reply fields, but not all of today's: an older hone's
    copy."""
    findings, seen = [], set()
    for role, (head, name, source) in REPLY_SOURCES.items():
        fields = reply_fields(head, name)
        agents = [gate["agent"] for pkg in cfg["packages"] for gate in pkg.get("gates", ())]
        for agent in agents if role == "gate" else [pkg[role] for pkg in cfg["packages"]]:
            path = Path(root) / ".claude" / "agents" / f"{agent}.md"
            if not fields or ":" in agent or agent in seen or not path.exists():
                continue
            seen.add(agent)
            text = path.read_text(encoding="utf-8")
            copied = [f for f in fields if re.search(rf"(?<!\w){re.escape(f)}:", text)]
            missing = [f for f in fields if not re.search(rf"(?<!\w){re.escape(f)}\b", text)]
            if len(copied) >= 2 and missing:
                findings.append(
                    Finding(
                        WARN,
                        f"agent {agent} holds a copy of the {role}'s reply fields from an older hone: it lacks "
                        f"{', '.join(missing)}",
                        f"update the copy from {source}, or remove it: the brief of each step carries the format",
                    )
                )
    return findings


def settings_files(root):
    return [
        Path(root) / ".claude" / "settings.json",
        Path(root) / ".claude" / "settings.local.json",
        Path.home() / ".claude" / "settings.json",
    ]


def read_settings(root):
    """What hone depends on in Claude Code's settings, from every settings file that applies to this project."""
    merged = {"allow": set(), "excluded": set(), "sandbox": False, "hooks": [], "broken": []}
    for path in settings_files(root):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            merged["broken"].append(path)
            continue
        merged["allow"].update(data.get("permissions", {}).get("allow", []))
        sandbox = data.get("sandbox", {})
        merged["excluded"].update(sandbox.get("excludedCommands", []))
        merged["sandbox"] = merged["sandbox"] or bool(sandbox.get("enabled"))
        for event, groups in data.get("hooks", {}).items():
            for group in groups:
                for hook in group.get("hooks", []):
                    merged["hooks"].append((path, event, hook.get("command", "")))
    return merged


def check_settings(root):
    settings = read_settings(root)
    findings = [
        Finding(FAIL, f"{path} is not valid JSON: Claude Code ignores it", "fix it") for path in settings["broken"]
    ]

    if settings["allow"] & set(PERMISSION_FORMS):
        findings.append(Finding(OK, "permissions allow the hone command"))
    else:
        findings.append(
            Finding(
                WARN,
                "no permission rule allows the hone command: Claude asks before each one",
                f'add "{PERMISSION_FORMS[0]}" to permissions.allow in {FIX_SETTINGS}',
            )
        )

    if not settings["sandbox"]:
        findings.append(Finding(OK, "the sandbox is off"))
    elif excluded := [form for form in SANDBOX_FORMS if form in settings["excluded"]]:
        findings.append(Finding(OK, f"the sandbox lets hone run outside it ({excluded[0]})"))
    else:
        problem = (
            "sandbox.excludedCommands has 'hone', which matches only `hone` with no arguments"
            if "hone" in settings["excluded"]
            else "the sandbox is on and does not exclude hone"
        )
        findings.append(
            Finding(
                FAIL,
                f"{problem}: hone cannot write its stores",
                f'add "{SANDBOX_FORMS[0]}" to sandbox.excludedCommands in {FIX_SETTINGS}',
            )
        )

    claude_md = Path(root) / "CLAUDE.md"
    if claude_md.exists() and re.search(r"\brtk\b", claude_md.read_text(encoding="utf-8")):
        rtk_allowed = settings["allow"] & {"Bash(rtk hone *)", "Bash(rtk hone:*)"}
        rtk_excluded = not settings["sandbox"] or settings["excluded"] & {"rtk hone *", "rtk hone:*"}
        if not (rtk_allowed and rtk_excluded):
            findings.append(
                Finding(
                    WARN,
                    "CLAUDE.md asks for an rtk prefix, so agents may type `rtk hone …`, which the rules for hone do"
                    " not match",
                    'add "Bash(rtk hone *)" to permissions.allow'
                    + (' and "rtk hone *" to sandbox.excludedCommands' if settings["sandbox"] else "")
                    + f" in {FIX_SETTINGS}, or say in CLAUDE.md to run hone without rtk",
                )
            )

    for path, event, command in settings["hooks"]:
        if event == "SubagentStop" and "log_subagent" in command:
            findings.append(
                Finding(
                    WARN,
                    f"{path} has a SubagentStop hook of its own that logs sub-agent reports: with hone's, each report"
                    " is logged twice",
                    "remove that hook",
                )
            )
        if event == "SessionEnd" and "archive" in command:
            findings.append(
                Finding(
                    WARN,
                    f"{path} has a SessionEnd hook of its own that archives runs: hone's hook archives them already",
                    "remove that hook",
                )
            )
    return findings


def check_storage(root, cfg):
    stores = check_local_stores(root) if cfg["storage"] == "local" else check_branch_stores(root)
    return stores + check_moved_stores(root)


def check_local_stores(root):
    findings = []
    for kind, name in storage.KINDS.items():
        path = storage.local_root(root) / name
        if (path / ".git").exists():
            findings.append(Finding(OK, f"{kind} store {path}"))
        else:
            findings.append(Finding(OK, f"{kind} store {path}: not created yet; hone creates it when it needs it"))
    return findings


def check_moved_stores(root):
    """Local stores of a repository of the same name whose recorded git directory is gone. The key of a local store
    hashes the path of the repository's git directory, so a project that moved finds its old store no more."""
    own = storage.local_root(root)
    if not own.parent.is_dir():
        return []
    name = storage.repo_name(root)
    key = re.compile(re.escape(name) + r"-[0-9a-f]{8}")
    findings = []
    for folder in sorted(own.parent.iterdir()):
        if folder == own or not key.fullmatch(folder.name):
            continue
        git_dir = storage.recorded_repository(folder)
        if git_dir is None or git_dir.exists():  # recorded nowhere, or another repository of the same name
            continue
        project = git_dir.parent if git_dir.name == ".git" else git_dir
        findings.append(
            Finding(
                WARN,
                f"{folder} holds the runs and audits of a repository named {name} at {project}, which is gone: if"
                " this project moved from there, they are its own, and hone no longer finds them",
                f"`hone import-storage {folder}` copies them into this project's store; {folder} can go after that",
            )
        )
    return findings


def check_branch_stores(root):
    findings = []
    reachable = storage.remote_has(storage.KINDS["archive"], root) is not None
    if not reachable:
        findings.append(
            Finding(
                WARN,
                f"{storage.REMOTE} cannot be reached: hone cannot push the stores, and other machines do not get them",
                "check the network and that git can push without asking for a password",
            )
        )
    for kind, name in storage.KINDS.items():
        local = storage.ref_exists(f"refs/heads/{name}", root)
        remote = storage.ref_exists(f"refs/remotes/{storage.REMOTE}/{name}", root)
        worktree = storage.find_worktree(name, root)
        if not local and not remote:
            findings.append(Finding(OK, f"{kind} branch {name}: not created yet; hone creates it when it needs it"))
            continue
        if worktree and not worktree.is_dir():
            findings.append(
                Finding(
                    WARN,
                    f"{kind} worktree {worktree} is registered, but its folder is gone",
                    "run `git worktree prune`; hone checks the branch out again when it needs it",
                )
            )
            continue
        if not worktree:
            findings.append(Finding(OK, f"{kind} branch {name}: hone checks it out when it first needs it"))
            continue
        status = storage.git("status", "--porcelain", cwd=worktree, check=False)
        if status.returncode:
            findings.append(
                Finding(
                    FAIL,
                    f"{kind} worktree {worktree} has lost its link to this repository, as after the project moved:"
                    " hone cannot write the store",
                    "run `git worktree repair` in the project",
                )
            )
            continue
        dirty = status.stdout.strip()
        if dirty:
            findings.append(
                Finding(WARN, f"{kind} worktree {worktree} has changes no commit holds", f"{PUBLISH} commits them")
            )
        unpushed = 0
        if local and remote:
            span = f"refs/remotes/{storage.REMOTE}/{name}..refs/heads/{name}"
            out = storage.git("rev-list", "--count", span, cwd=root, check=False).stdout.strip()
            unpushed = int(out) if out.isdigit() else 0
        if local and not remote:
            findings.append(Finding(WARN, f"{kind} branch {name} is not on {storage.REMOTE}", f"{PUBLISH} pushes it"))
        elif unpushed:
            findings.append(
                Finding(
                    WARN,
                    f"{kind} branch {name}: {plural(unpushed, 'commit')} not pushed",
                    f"{PUBLISH} pushes " + ("it" if unpushed == 1 else "them"),
                )
            )
        elif not dirty:
            findings.append(Finding(OK, f"{kind} worktree {worktree}"))
    return findings


def check_plans_ignored(root):
    """plans/ holds one task's working files: committed, they conflict between branches and land in every checkout."""
    tracked = storage.git("ls-files", "plans", cwd=root, check=False).stdout.splitlines()
    probe = storage.git("check-ignore", "-q", "--no-index", "plans/implementation-plan.md", cwd=root, check=False)
    ignored = probe.returncode == 0
    harm = "branches that run in parallel conflict on them, and every checkout made after a merge starts with a run"
    if tracked:
        shown = ", ".join(tracked[:3]) + (", …" if len(tracked) > 3 else "")
        steps = "" if ignored else 'add "plans/" to .gitignore, then '
        return [
            Finding(
                WARN,
                f"git tracks {plural(len(tracked), 'file')} in plans/ ({shown}): {harm}",
                f"{steps}`git rm -r --cached plans` and commit; the files stay on disk",
            )
        ]
    if not ignored:
        return [
            Finding(
                WARN,
                f"git does not ignore plans/: a run's files can be committed, and then {harm}",
                'the next `hone start` adds it to .git/info/exclude; or add "plans/" to .gitignore',
            )
        ]
    return [Finding(OK, "git ignores plans/")]


def check_current_run(root):
    plans = Path(root) / "plans"
    state = archive.plans_state(plans)
    if state == "orphan":
        return [
            Finding(
                WARN,
                "plans/progress.md has no plan beside it: /hone:development would take it for the next run's",
                "delete plans/progress.md",
            )
        ]
    if state == "stale":
        return [
            Finding(
                WARN,
                "plans/progress.md is left from an archived run, beside a plan that has not run: /hone:development"
                " would take it for this plan's and skip the steps it marks done",
                "`hone start` removes it",
            )
        ]
    if state == "finished":
        return [
            Finding(
                WARN,
                "the run in plans/ is finished but not archived: a retro cannot learn from it",
                "hone finish --status done",
            )
        ]
    return [
        Finding(
            OK,
            {
                "empty": "no run in plans/",
                "unrun": "a plan in plans/ that has not run yet",
                "running": "a run is in progress in plans/",
                "archived": "the run in plans/ is archived; `hone start` clears it before the next task",
            }[state],
        )
    ]


def store_path(root, cfg, kind):
    """The store's directory when it exists, without creating or checking out anything."""
    name = storage.KINDS[kind]
    if cfg["storage"] == "branch":
        path = storage.find_worktree(name, root)
        return path if path and path.is_dir() else None
    path = storage.local_root(root) / name
    return path if (path / ".git").exists() else None


def run_status(run_dir):
    try:
        return json.loads((run_dir / "run.json").read_text(encoding="utf-8")).get("status")
    except (OSError, ValueError, AttributeError):
        return None


def event_key(event):
    """What two copies of one report share: a second hook that logs it writes the same fields again."""
    head = json.dumps(event.get("head"), sort_keys=True)
    return event.get("agent_id"), event.get("kind"), event.get("step"), head, event.get("report")


def check_runs(root, cfg):
    store = store_path(root, cfg, "archive")
    if store is None:
        return []
    silent, doubled = [], []
    for run_id in archive.all_runs(store)[-RECENT_RUNS:]:
        run_dir = store / "runs" / run_id
        events = archive.read_events(run_dir / "events.jsonl")
        if not events and run_status(run_dir) == "done":  # an abandoned run may have stopped before any report
            silent.append(run_id)
        keys = [event_key(e) for e in events]
        if len(set(keys)) < len(keys):
            doubled.append(run_id)
    findings = []
    if silent:
        findings.append(
            Finding(
                WARN,
                f"runs archived without a single sub-agent report: {', '.join(silent)}",
                "check that /hooks lists hone's SubagentStop hook, and the error log below",
            )
        )
    if doubled:
        findings.append(
            Finding(
                WARN,
                f"runs with reports logged twice: {', '.join(doubled)}",
                "another SubagentStop hook logs reports too: remove it",
            )
        )
    if not findings:
        findings.append(Finding(OK, f"the latest {RECENT_RUNS} archived runs each logged their reports once"))
    return findings


def project_dirs(root):
    """Every worktree of the repository: an error in any of them belongs to this project."""
    dirs = {Path(root).resolve()}
    for line in storage.git("worktree", "list", "--porcelain", cwd=root, check=False).stdout.splitlines():
        if line.startswith("worktree "):
            dirs.add(Path(line.removeprefix("worktree ")).resolve())
    return dirs


def belongs(project, dirs):
    """Whether PROJECT is in one of DIRS, and not in another repository nested inside it."""
    try:
        path = Path(project).resolve()
    except (OSError, ValueError, TypeError):
        return False
    for folder in (path, *path.parents):
        if folder in dirs:
            return True
        if (folder / ".git").exists():  # the root of another repository
            return False
    return False


ERROR_FIXES = {
    "hook guard_archive": "the guard let tool calls through while it failed: the archive was not protected then",
    "hook log_subagent": "reports of those sub-agents are missing from their runs",
    "hook remind_retro": "a task started then without the reminder of a retro, if one was due",
    "hook after_compact": "an architect session compacted then was not reminded to read its notes again",
    "hone auto": "a finished run may not have been archived at the end of its session: check `hone pending`, and run"
    " `hone finish --status done` in its worktree",
}


def check_errors(root):
    since = datetime.now(timezone.utc) - timedelta(days=ERROR_DAYS)
    dirs = project_dirs(root)
    recent = []
    for entry in errlog.read():
        try:
            when = datetime.fromisoformat(entry.get("ts", ""))
        except ValueError:
            continue
        if when >= since and belongs(entry.get("project"), dirs):
            recent.append(entry)
    if not recent:
        return [Finding(OK, f"no errors logged in the last {ERROR_DAYS} days")]
    findings = []
    for source in sorted({entry.get("source", "?") for entry in recent}):
        own = [entry for entry in recent if entry.get("source") == source]
        last = own[-1]
        findings.append(
            Finding(
                WARN,
                f"{source}: {plural(len(own), 'error')} in the last {ERROR_DAYS} days; the latest, {last.get('ts')}:"
                f" {last.get('error')} ({last.get('where')})",
                ERROR_FIXES.get(source, "see the error; run the command again to check whether it still happens"),
            )
        )
    return findings


# ---------------------------------------------------------------- the report


def run(root):
    """Every finding, as (section, Finding)."""
    config_findings, cfg = check_config(root)
    if cfg:
        config_findings += check_agent_copies(root, cfg)
    sections = [("Python", check_python()), ("Configuration", config_findings)]
    if cfg:
        sections.append(("git", check_git(root, cfg)))
    sections.append(("Claude Code settings", check_settings(root)))
    if cfg:
        sections += [
            ("Stores", check_storage(root, cfg)),
            ("Runs", check_plans_ignored(root) + check_current_run(root) + check_runs(root, cfg)),
        ]
    sections.append(("Error log", check_errors(root)))
    return [(section, finding) for section, findings in sections for finding in findings]


def cmd_doctor(_args):
    top = storage.git("rev-parse", "--show-toplevel", check=False).stdout.strip()
    if not top:
        print("[FAIL] not inside a git repository: hone works in one\n       fix: run it in the project's repository")
        raise SystemExit(1)
    root = Path(top)
    print(f"hone doctor: {root}")
    print(f"hone {archive.plugin_version()}, error log {errlog.log_path()}\n")
    findings = run(root)
    section = None
    for name, finding in findings:
        if name != section:
            print(f"{name}:")
            section = name
        print(f"  [{finding.level:>4}] {finding.message}")
        if finding.fix:
            print(f"         fix: {finding.fix}")
    failed = sum(1 for _, f in findings if f.level == FAIL)
    warned = sum(1 for _, f in findings if f.level == WARN)
    if failed or warned:
        print(f"\n{plural(failed, 'problem')}, {plural(warned, 'warning')}.")
    else:
        print("\nEverything hone needs is in place.")
    if failed:
        raise SystemExit(1)
