"""Archive /hone:development runs and summarise them for /hone:retro.

The archive is a store of hone.storage, outside every checkout of the code, so every worktree of the repository
shares it and code searches do not walk into it. Its path contains "hone-archive": that is how the guard hook
recognises it. Agents never touch it directly (hooks/guard_archive.py blocks them); /hone:retro reaches it through
the `hone` command, whose commands never print its path, except `hone archive-path`, which is for the user.

  runs/<run_id>/   requirements.md, implementation-plan.md, progress.md, events.jsonl (each event with its cost),
                   sessions.json (what each session of the run cost, its sub-agents included), run.json (what the run
                   was: branch, task type, plugin and prompt versions). What it did and cost is not stored: summary
                   measures it from the other files on every call, so a fix to the metrics applies to every run
  retros/<date>.md written by /hone:retro; its line "Runs covered: a, b" marks those runs as reviewed, and its line
                   "Audit covered: <file>, RF-<n>" names the audit it reviewed
  auto.log         what the SessionEnd hook archived (its errors go to hone's error log, lib/hone/errlog.py)

A plan is archived once: plans/.archived records the hash of the plan it archived, and finish and auto skip a plan
with that hash (finish --force archives it again). Events carry the hash of their plan, so events left over from an
earlier plan never land in a later run.

Standard library only.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from hone import config, errlog, storage
from hone.page import retro_page
from hone.transcript import measure_session, session_kind

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
NOTES = "architect-notes.md"  # /hone:architect: what it found and decided, kept on disk as it explores
# hone:plan-arbiter: steps added to the plan during the run. The plan itself never changes once it runs: its hash is
# the run's identity, stamped on every event.
ADDED_STEPS = "added-steps.md"
PLAN_FILES = ("requirements.md", NOTES, "implementation-plan.md", "progress.md", ADDED_STEPS)
SESSIONS = "sessions.json"  # hooks/log_session.py: what each session of the run cost
REVIEWED = "reviewed.json"  # hone brief: the tree each step's last review saw
RUN_STATE = ("events.jsonl", SESSIONS, REVIEWED, ".archived")  # what the hooks and the archive write in plans/
SHOWABLE = PLAN_FILES + ("events.jsonl", SESSIONS, "run.json")
# What the hook records of each sub-agent's cost, summed per step and per run.
USAGE_KEYS = ("seconds", "input_tokens", "cache_read_tokens", "output_tokens")
# A Bash call that ran longer than the Bash tool's longest timeout, 10 minutes, waited: for the user to approve it, or
# while the machine slept. It is no slow command, and its time is left out of the agent's minutes.
BASH_MAX_SECONDS = 600
# What summary sums over sessions; their largest context is kept apart, as the largest of them.
SESSION_KEYS = ("turns",) + USAGE_KEYS
# The order of the session kinds in summary: the pipeline's phases, then sessions that ran no hone skill.
SESSION_ORDER = ("requirements", "architect", "development", "other")
# A sub-agent's task in the Cost by task table. "fix, continued": a coder continued with SendMessage for its fix round;
# "review, again": a review of a step that was reviewed before in the run (after a fix round or an amendment).
TASK_ORDER = ("implement", "fix", "fix, continued", "review", "review, again", "arbitration")
NOT_A_RUN = {"retro", "audit", "init", "doctor"}  # sessions of these skills are never a run's
RUN_STARTERS = {"requirements", "architect"}  # the sessions recorded before a run has a plan
# The task types a plan states in its header (skills/architect); metrics compare only within one type.
TASK_TYPES = ("feature", "change", "fix", "removal", "refactor")
# The prompt files a run loads, by owner: their size is what /hone:retro keeps from growing unchecked. The project's
# .claude/hone/<name>.md are its additions to the plugin's skill or agent of that name.
PLUGIN_PROMPTS = ("agents/*.md", "skills/*/SKILL.md", "briefs/*.md", "docs/*.md")
PROJECT_PROMPTS = ("CLAUDE.md", ".claude/agents/*.md", ".claude/skills/*/SKILL.md", ".claude/hone/*.md")


# ---------------------------------------------------------------- git and paths


def git(*args, cwd=None):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def worktree_root(cwd=None):
    return Path(git("rev-parse", "--show-toplevel", cwd=cwd) or cwd or os.getcwd())


def project_storage(root):
    try:
        return config.load(root)["storage"]
    except config.ConfigError as error:
        raise SystemExit(str(error))


def archive_dir(cwd=None):
    """The archive store of the project at CWD, created when it is missing."""
    root = worktree_root(cwd)
    try:
        path = storage.ensure("archive", project_storage(root), root)
    except storage.GitError as error:
        raise SystemExit(f"The archive cannot be set up: {error}")
    marker = storage.KINDS["archive"]
    if marker not in str(path):
        raise SystemExit(f"The archive {path} needs '{marker}' in its path for the guard hook.")
    return path


def publish_archive(done, message, cwd=None, push_now=True):
    """Commit everything new in the archive, and push it in branch storage. DONE says what happened, for messages.

    A failed commit ends the command. A failed push only warns: the commit stays and the next push sends it."""
    root = worktree_root(cwd)
    try:
        storage.publish("archive", project_storage(root), message, root, push_now=push_now)
    except storage.PushError as error:
        print(f"{done}, committed but not pushed: {error}", file=sys.stderr)
    except storage.GitError as error:
        raise SystemExit(f"{done}, but not committed: {error}")


def plugin_version():
    """The plugin's version; for a git checkout of the plugin also its commit, and -dirty with uncommitted changes."""
    try:
        version = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        version = "unknown"
    if git("rev-parse", "--show-toplevel", cwd=PLUGIN_ROOT) == str(PLUGIN_ROOT):
        sha = git("rev-parse", "--short", "HEAD", cwd=PLUGIN_ROOT)
        dirty = "-dirty" if git("status", "--porcelain", cwd=PLUGIN_ROOT) else ""
        version += f"+{sha or 'uncommitted'}{dirty}"
    return version


def plan_sha(plans):
    """Short hash of the plan: the identity of a run (the hook stamps it on every event)."""
    return hashlib.sha256((plans / "implementation-plan.md").read_bytes()).hexdigest()[:12]


def archived_marker(plans):
    try:
        return json.loads((plans / ".archived").read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fmt: skip
        return {}


def written_before_archive(plans, name):
    """Whether plans/NAME was last written before the latest archive in this worktree: then it belongs to that run."""
    marker, path = plans / ".archived", plans / name
    return marker.exists() and path.exists() and path.stat().st_mtime <= marker.stat().st_mtime


def plans_state(plans):
    """What plans/ holds:
    empty     no plan and no progress
    orphan    a progress file without a plan
    unrun     a plan whose run has not started
    stale     a plan whose run has not started, beside the progress of the run archived before it, which
              /hone:development would take for its own and resume
    running   a plan with steps not done
    finished  a plan with every step done, not archived yet
    archived  a plan that is archived
    """
    if not (plans / "implementation-plan.md").exists():
        return "orphan" if (plans / "progress.md").exists() else "empty"
    if archived_marker(plans).get("plan_sha") == plan_sha(plans):
        return "archived"
    if not (plans / "progress.md").exists():
        return "unrun"
    if written_before_archive(plans, "progress.md"):
        return "stale"
    return "finished" if all_steps_done(plans) else "running"


# ---------------------------------------------------------------- markdown parsing


def tables(markdown):
    """Every Markdown table in the text, as a list of row dicts keyed by header cell."""
    found, block = [], []
    for line in markdown.splitlines() + [""]:
        if line.strip().startswith("|"):
            block.append(line)
            continue
        if len(block) >= 2:
            cells = [[c.strip() for c in row.strip().strip("|").split("|")] for row in block]
            header, rows = cells[0], [r for r in cells[1:] if not all(re.fullmatch(r":?-+:?", c) for c in r if c)]
            found.append([dict(zip(header, r)) for r in rows])
        block = []
    return found


def table_with(markdown, *columns):
    for table in tables(markdown):
        if table and all(c in table[0] for c in columns):
            return table
    return []


def to_int(value):
    match = re.search(r"\d+", value or "")
    return int(match.group()) if match else 0


def step_key(cell):
    """The id of a step from a cell that may also hold its title or markup ("S01 Storage: add …", "**E1**",
    "ENG-1")."""
    match = re.search(r"[A-Z]+(?:-?\d+)?[a-z]?", cell or "")
    return match.group() if match else "?"


def section_items(report, field):
    """Number of items under FIELD: in a sub-agent report (0 for "none")."""
    match = re.search(rf"^{field}:(.*?)(?=^[A-Z_]+:|\Z)", report, re.MULTILINE | re.DOTALL)
    if not match:
        return 0
    body = match.group(1).strip()
    # "none", also when prose follows it ("none. The step keeps …"), but not "None of the tests …".
    if not body or re.match(r'"?none\b(?!\s+of\b)', body, re.IGNORECASE):
        return 0
    numbered = re.findall(r"^\s*\d+[.)]\s", body, re.MULTILINE)
    return len(numbered) or 1


# ---------------------------------------------------------------- run.json


def read_events(path):
    """The events in a JSONL log; none when it is missing, and a line that does not parse is skipped."""
    events = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    return events


def read_sessions(path):
    """The sessions of a run by id, as hooks/log_session.py writes them; none when the file is missing or broken."""
    try:
        sessions = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fmt: skip
        return {}
    return sessions if isinstance(sessions, dict) else {}


def write_sessions(path, sessions):
    """Replace the sessions file in one rename, so that a reader never sees half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}")
    temporary.write_text(json.dumps(sessions, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def record_session(data, project):
    """Write what a session has cost so far, its sub-agents included, from the input of a Stop or SessionEnd hook.

    The entry goes to plans/sessions.json, and once the run is archived (/hone:development archives it in its last
    turn) to the archived run, with plans/progress.md as it is now: there only for a session the run already holds,
    or a /hone:development session. Other
    sessions after the archive belong to no run. Before a run has a plan, only /hone:requirements and /hone:architect
    sessions count: they start it. /hone:retro, /hone:audit, /hone:init and /hone:doctor sessions never do.

    Stop can read the transcript before Claude Code has written the turn's last message; SessionEnd, which `hone auto`
    serves, measures the session once it is complete."""
    path, session_id = data.get("transcript_path") or "", data.get("session_id")
    plans = Path(project) / "plans"
    if not path or not session_id or not plans.is_dir():  # no run here, or not yet: the last turn writes it whole
        return
    state = plans_state(plans)
    if state == "orphan":
        return
    kind = session_kind(path)
    if kind in NOT_A_RUN or (state == "empty" and kind not in RUN_STARTERS):
        return

    if state != "archived":
        sessions = read_sessions(plans / SESSIONS)
        sessions[session_id] = measure_session(path, kind, sessions.get(session_id))
        write_sessions(plans / SESSIONS, sessions)
        return

    root = worktree_root(project)
    run_id = archived_marker(plans).get("run_id")
    run = archive_dir(root) / "runs" / (run_id or "")
    if not run_id or not run.is_dir():
        return
    sessions = read_sessions(run / SESSIONS)
    if session_id not in sessions and kind != "development":
        return
    sessions[session_id] = measure_session(path, kind, sessions.get(session_id))
    write_sessions(run / SESSIONS, sessions)
    progress_into(plans, run)
    # Committed, not pushed: a hook keeps the session waiting, and the next publish of the archive pushes it.
    storage.publish("archive", project_storage(root), f"archive: {run_id} sessions", root, push_now=False)


def record_event(event, project):
    """Add a sub-agent's event, which the SubagentStop hook has just written to plans/events.jsonl, to its archived run
    when the run is archived already: the extra steps the user asks for after the report run then. plans/progress.md,
    which records those steps, goes along as it is now (the orchestrator's turns copy its later edits).

    The event stays in plans/events.jsonl too, where `hone brief` reads what the step's coder reported."""
    plans = Path(project) / "plans"
    if plans_state(plans) != "archived":
        return
    marker = archived_marker(plans)
    root = worktree_root(project)
    run_id = marker.get("run_id")
    run = archive_dir(root) / "runs" / (run_id or "")
    if not run_id or event.get("plan_sha") != marker.get("plan_sha") or not run.is_dir():
        return
    with open(run / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    progress_into(plans, run)
    # Committed, not pushed: a hook keeps the session waiting, and the next publish of the archive pushes it.
    storage.publish("archive", project_storage(root), f"archive: {run_id} events", root, push_now=False)


def progress_into(plans, run):
    """Copy plans/progress.md to the archived RUN it belongs to: the extra steps after the report change it."""
    if (plans / "progress.md").exists():
        shutil.copy2(plans / "progress.md", run / "progress.md")


def plan_type(plans):
    """The task type the plan states in its header line `- Type: <type>`, or "" when it states none."""
    plan = (plans / "implementation-plan.md").read_text(encoding="utf-8")
    match = re.search(r"^- Type:\s*`?(\w+)", plan, re.MULTILINE)
    return match.group(1).lower() if match and match.group(1).lower() in TASK_TYPES else ""


def new_tools():
    return {"agents": 0, "calls": 0, "failed": {}, "polls": 0, "repeated": [], "slow": [], "waits": [],
            "result_chars": {}, "reads": []}  # fmt: skip


def waited(tools):
    """The calls of a tool summary that waited (BASH_MAX_SECONDS), and its slow calls that did not. Events logged
    before hone kept the waits apart have them among the slow calls."""
    slow = tools.get("slow", [])
    waits = tools.get("waits", []) + [item for item in slow if item.get("seconds", 0) > BASH_MAX_SECONDS]
    return waits, [item for item in slow if item.get("seconds", 0) <= BASH_MAX_SECONDS]


def add_tools(into, tools):
    """Add one agent's tool summary (an event's "tools", or a sum of them) into INTO."""
    into["agents"] += tools.get("agents", 1)
    calls = tools.get("calls", 0)
    into["calls"] += calls if isinstance(calls, int) else sum(calls.values())
    for kind, n in tools.get("failed", {}).items():
        into["failed"][kind] = into["failed"].get(kind, 0) + n
    into["polls"] += tools.get("polls", 0)
    into["repeated"] += tools.get("repeated", [])
    waits, slow = waited(tools)
    into["slow"] += slow
    into["waits"] += waits
    for tool, chars in tools.get("result_chars", {}).items():
        into["result_chars"][tool] = into["result_chars"].get(tool, 0) + chars
    into["reads"] += tools.get("reads", [])


def agent_reports(events):
    """One event per task of a sub-agent (one orchestrator message), in the order they finished.

    A sub-agent that ends its turn to wait for its own background command stops more than once, and the hook logs
    each stop with the cost of its task so far. The event of a task here is its last report (the last stop with a
    STATUS, VERDICT or DECISION line, or the last stop when none has one) with the cost and tool calls of its last
    stop. A coder continued for a fix round has a task per message, told apart by task_no. An event without an agent
    id, from an older hook, stands alone."""
    groups, order = {}, []
    for index, ev in enumerate(events):
        key = (ev["agent_id"], ev.get("task_no")) if ev.get("agent_id") else f"#{index}"
        if key not in groups:
            groups[key] = []
        groups[key].append(ev)
        order = [k for k in order if k != key] + [key]
    merged = []
    for key in order:
        stops = groups[key]
        report = next((ev for ev in reversed(stops) if ev.get("head")), stops[-1])
        last = stops[-1]
        merged.append({**report, **{field: last[field] for field in ("usage", "tools") if field in last}})
    return merged


def task_of(ev, reviewed):
    """The row of the Cost by task table an event goes to; REVIEWED holds the steps reviewed before it."""
    kind = ev.get("kind") or "?"
    if kind == "fix" and (ev.get("task_no") or 0) > 1:
        return "fix, continued"
    if kind == "review":
        again = ev.get("step") in reviewed
        reviewed.add(ev.get("step"))
        return "review, again" if again else kind
    return kind


def measure_run(plans, events):
    """What a run did and cost, from its plan, progress and events.

    summary computes it afresh on every call and run.json does not store it, so a fix to these metrics applies to
    every archived run at once."""
    events = agent_reports(events)
    plan = (plans / "implementation-plan.md").read_text(encoding="utf-8")
    progress_path = plans / "progress.md"
    progress = progress_path.read_text(encoding="utf-8") if progress_path.exists() else ""

    agents = {
        step_key(row.get("Step")): row.get("Agent / skill", "") for row in table_with(plan, "Step", "Agent / skill")
    }

    def new_step(key, row=None):
        row = row or {}
        return {
            "agent": agents.get(key, ""),
            "fix_rounds": to_int(row.get("Fix rounds")),
            "arbitrations": to_int(row.get("Arbitrations")),
            "plan_defects": 0,
            "replans": 0,
            "reviews": [],
            "arbiter_decisions": [],
            "models": [],
            **dict.fromkeys(USAGE_KEYS, 0),
        }

    steps, tools, tasks, reviewed, agent_models = {}, {}, {}, set(), {}
    for row in table_with(progress, "Step", "Status"):
        key = step_key(row["Step"])
        steps[key] = new_step(key, row)
    for ev in events:
        key = step_key(ev.get("step"))
        step = steps.setdefault(key, new_step(key))
        if ev.get("tools"):
            located = {
                field: [{**item, "step": key} for item in ev["tools"].get(field, [])]
                for field in ("repeated", "slow", "waits", "reads")
            }
            add_tools(tools.setdefault(ev.get("agent_type") or "?", new_tools()), ev["tools"] | located)
        usage = dict(ev.get("usage") or {})
        if usage:
            waits, _ = waited(ev.get("tools") or {})
            usage["seconds"] = max(0, usage.get("seconds", 0) - sum(item.get("seconds", 0) for item in waits))
        for usage_key in USAGE_KEYS:
            step[usage_key] += usage.get(usage_key, 0)
        task = task_of(ev, reviewed)
        if usage:
            sums = tasks.setdefault(task, {"tasks": 0, "turns": 0, **dict.fromkeys(USAGE_KEYS, 0)})
            sums["tasks"] += 1
            for usage_key in ("turns",) + USAGE_KEYS:
                sums[usage_key] += usage.get(usage_key, 0)
        if usage.get("model"):
            agent = ev.get("agent_type") or ev.get("kind") or "?"
            for models in (step["models"], agent_models.setdefault(agent, [])):
                if usage["model"] not in models:
                    models.append(usage["model"])
        head, report = ev.get("head") or {}, ev.get("report") or ""
        if ev.get("kind") in ("implement", "fix"):
            if ev.get("agent_type"):
                step["agent"] = ev["agent_type"]  # the coder that ran, whatever the plan's cell says
            if head.get("STATUS") == "PLAN_DEFECT":
                step["plan_defects"] += 1
        elif ev.get("kind") == "review":
            step["reviews"].append(
                {"blocking": section_items(report, "BLOCKING"), "cleanup": section_items(report, "CLEANUP")}
            )
        elif ev.get("kind") == "arbitration":
            step["arbiter_decisions"].append(head.get("DECISION", ""))
            step["replans"] += head.get("DECISION") == "REPLAN"

    reviews = [r for s in steps.values() for r in s["reviews"]]
    totals = {
        "steps": len([s for s in steps if s != "?"]),
        "fix_rounds": sum(s["fix_rounds"] for s in steps.values()),
        "reviews": len(reviews),
        "blocking": sum(r["blocking"] for r in reviews),
        "cleanup_found": sum(r["cleanup"] for r in reviews),
        "plan_defects": sum(s["plan_defects"] for s in steps.values()),
        "arbitrations": sum(s["arbitrations"] for s in steps.values()),
        "escalations": sum(d.count("ESCALATE") for s in steps.values() for d in s["arbiter_decisions"]),
        "replans": sum(s["replans"] for s in steps.values()),
        "amendments": len({row["ID"].split(".")[0] for row in table_with(progress, "ID", "Replaces")}),
        "stops": len(table_with(progress, "Step", "Reason")),
        **{key: sum(s[key] for s in steps.values()) for key in USAGE_KEYS},
    }
    return {
        "events_logged": len(events),
        "events_with_usage": sum(1 for ev in events if ev.get("usage")),
        "totals": totals,
        "steps": steps,
        "tasks": tasks,
        "tools": tools,
        "agent_models": agent_models,
    }


def new_session_sums():
    return {"sessions": 0, "models": [], "max_context": 0, **dict.fromkeys(SESSION_KEYS, 0)}


def add_usage(into, usage):
    into["sessions"] += 1
    for key in SESSION_KEYS:
        into[key] += usage.get(key, 0)
    into["max_context"] = max(into["max_context"], usage.get("max_context", 0))
    if usage.get("model") and usage["model"] not in into["models"]:
        into["models"].append(usage["model"])


def measure_sessions(sessions, events):
    """What the sessions of a run cost: their main conversations by kind, all their sub-agents, and of the
    /hone:development sub-agents the ones no event logged (launched outside the orchestrator's templates, or while
    its hook was missing). Sub-agents of other sessions, such as the architect's searches, are no pipeline agents."""
    logged = {ev.get("agent_id") for ev in events}
    kinds, phases, subagents, unlogged = {}, {}, new_session_sums(), new_session_sums()
    for session in sessions.values():
        kind = session.get("kind") or "other"
        add_usage(kinds.setdefault(kind, new_session_sums()), session.get("usage") or {})
        for phase, usage in (session.get("phases") or {}).items():
            add_usage(phases.setdefault(f"{kind}: {phase}", new_session_sums()), usage)
        for agent_id, agent in (session.get("subagents") or {}).items():
            add_usage(subagents, agent.get("usage") or {})
            if kind == "development" and agent_id not in logged:
                add_usage(unlogged, agent.get("usage") or {})
    return {"kinds": kinds, "phases": phases, "subagents": subagents, "unlogged": unlogged}


def build_run(plans, run_id, status):
    """What a run was, for run.json: what it did and cost is measure_run's, from the archived files.

    Its prompts come from two owners: the plugin (plugin_version) and the project (prompts_version, the project's
    last commit that touched .claude/ or CLAUDE.md, and prompts_dirty)."""
    root = plans.parent
    return {
        "run_id": run_id,
        "plan_sha": plan_sha(plans),
        "task_type": plan_type(plans),
        "status": status,
        "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD", cwd=root),
        "plugin_version": plugin_version(),
        "prompts_version": git("log", "-1", "--format=%h", "--", ".claude", "CLAUDE.md", cwd=root),
        "prompts_dirty": bool(git("status", "--porcelain", "--", ".claude", "CLAUDE.md", cwd=root)),
    }


# ---------------------------------------------------------------- commands


def archive_run(root, status):
    """Archive the run in ROOT/plans and return its directory."""
    plans = root / "plans"
    sha = plan_sha(plans)
    title = re.search(
        r"^# Implementation Plan:\s*(.+)$", (plans / "implementation-plan.md").read_text(encoding="utf-8"), re.MULTILINE
    )
    slug = re.sub(r"[^a-z0-9]+", "-", (title.group(1) if title else "run").lower()).strip("-")[:50] or "run"
    base = f"{datetime.now():%Y-%m-%d-%H%M}-{slug}"
    runs_dir = archive_dir(root) / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_id, n = base, 1
    while True:
        try:
            (runs_dir / run_id).mkdir()
            break
        except FileExistsError:  # two archives in the same minute
            n += 1
            run_id = f"{base}-{n}"
    dest = runs_dir / run_id

    # The log may still hold events of an earlier plan in this worktree; the hook stamps each with its plan's hash.
    events = [ev for ev in read_events(plans / "events.jsonl") if ev.get("plan_sha") == sha]
    run = build_run(plans, run_id, status)
    for name in PLAN_FILES + (SESSIONS,):
        if (plans / name).exists():
            shutil.copy2(plans / name, dest / name)
    with open(dest / "events.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in events)
    (plans / "events.jsonl").unlink(missing_ok=True)  # the next run starts a fresh log
    (plans / REVIEWED).unlink(missing_ok=True)
    (plans / SESSIONS).unlink(missing_ok=True)  # the hook adds the rest of this run's sessions to the archived copy
    (dest / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (plans / ".archived").write_text(json.dumps({"plan_sha": sha, "run_id": run_id}) + "\n", encoding="utf-8")
    return dest


def cmd_finish(args):
    root = worktree_root()
    plans = root / "plans"
    if not (plans / "implementation-plan.md").exists():
        raise SystemExit(f"No plan at {plans / 'implementation-plan.md'}.")
    marker = archived_marker(plans)
    if marker.get("plan_sha") == plan_sha(plans) and not args.force:
        print(f"Already archived as {marker.get('run_id')}; nothing to do (--force archives it again).")
        return
    dest = archive_run(root, args.status)
    publish_archive(f"Archived as {dest.name}", f"archive: {dest.name} ({args.status})", root)
    print(f"Archived as {dest.name}.")
    print("\n".join(run_card(archive_dir(root), dest.name)))


def counted(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def tokens(n):
    return f"{n / 1_000_000:.1f}M" if n >= 1_000_000 else f"{n / 1000:.0f}k"


def run_card(archive, run_id):
    """A few lines on what the run did and cost, and what to run next, for the user at the end of the run."""
    run = measured_run(archive, run_id)
    t = run["totals"]
    lines = [
        (
            f"This run: {counted(t['steps'], 'step')}, {counted(t['fix_rounds'], 'fix round')},"
            f" {counted(t['blocking'], 'blocking review finding')}, {counted(t['amendments'], 'plan amendment')}."
        )
    ]
    if run.get("events_with_usage"):
        read_in = t["input_tokens"] + t["cache_read_tokens"]
        cached = f", {t['cache_read_tokens'] / read_in:.0%} of them cache reads" if read_in else ""
        lines.append(
            f"Sub-agents: {t['seconds'] / 60:.0f} min, {tokens(t['output_tokens'])} output and"
            f" {tokens(read_in)} input tokens{cached}."
        )
    else:
        lines.append("Sub-agents: time and tokens not logged.")
    covered = covered_runs(archive)
    pending = len([r for r in all_runs(archive) if r not in covered])
    lines.append(
        f"{counted(pending, 'run')} no retro has reviewed yet: /hone:retro proposes prompt fixes from them."
        " `hone summary` compares runs."
    )
    return lines


def ignore_plans(root):
    """Keep plans/ out of git with nothing to commit: unless git ignores it already, add it to the repository's
    info/exclude, which every worktree of the repository shares."""
    if git("check-ignore", "plans/", cwd=root):
        return
    exclude = git("rev-parse", "--git-path", "info/exclude", cwd=root)
    if not exclude:
        return
    path = root / exclude
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "plans/\n", encoding="utf-8")
    print(f"Added plans/ to {exclude}: git ignores it in this repository now, with nothing to commit.")


def cmd_start(_args):
    """Before a new task, /hone:requirements and /hone:architect run this: plans/ must hold no run that the new plan
    would be mixed up with. A run that is archived is cleared (one that is finished is archived first); the files of
    the new task, written after the archive, stay. Fails, changing nothing, while a run is unfinished."""
    root = worktree_root()
    ignore_plans(root)
    plans = root / "plans"
    state = plans_state(plans)
    if state == "empty":
        print("plans/ holds no run: ready for a new task.")
    elif state == "unrun":
        print("plans/ holds a plan that has not run yet: revise it, or replace it with the plan of a new task.")
    elif state == "orphan":
        raise SystemExit(
            "plans/progress.md has no plan beside it: the state of a run whose plan was removed, which "
            "/hone:development would take for the next run's. Delete plans/progress.md, then run `hone start` again."
        )
    elif state == "running":
        rows = table_with((plans / "progress.md").read_text(encoding="utf-8"), "Step", "Status")
        done = sum(1 for r in rows if r.get("Status", "").strip("`* ").lower() == "done")
        raise SystemExit(
            f"plans/ holds an unfinished run: {done} of {len(rows)} steps done. Continue it with /hone:development, "
            "or end it with `hone finish --status abandoned`; then run `hone start` again."
        )
    elif state == "stale":
        run_id = archived_marker(plans).get("run_id")
        for name in ("progress.md", ADDED_STEPS) + RUN_STATE:
            (plans / name).unlink(missing_ok=True)
        print(
            f"Removed plans/progress.md, left from the archived run {run_id}. The plan beside it has not run yet: "
            "revise it, or replace it with the plan of a new task."
        )
    elif state in ("finished", "archived"):
        if state == "finished":
            dest = archive_run(root, "done")
            publish_archive(f"Archived as {dest.name}", f"archive: {dest.name} (done)", root)
            print(f"The finished run in plans/ was not archived yet: archived as {dest.name}.")
        run_id = archived_marker(plans).get("run_id")
        # Requirements and notes written after the archive are the next task's; the plan and progress are the
        # archived run's.
        kept = [n for n in ("requirements.md", NOTES) if (plans / n).exists() and not written_before_archive(plans, n)]
        cleared = [n for n in PLAN_FILES if n not in kept]
        for name in cleared + list(RUN_STATE):
            (plans / name).unlink(missing_ok=True)
        print(f"Cleared the archived run {run_id} from plans/: ready for a new task.")
        for name in kept:
            print(f"Kept plans/{name}: it was written after that run was archived.")


def all_steps_done(plans):
    progress = plans / "progress.md"
    if not progress.exists():
        return False
    rows = table_with(progress.read_text(encoding="utf-8"), "Step", "Status")
    return bool(rows) and all(r.get("Status", "").strip("`* ").lower() == "done" for r in rows)


def cmd_auto(_args):
    """SessionEnd hook. Records what the session cost, complete now, then archives a finished run that
    /hone:development did not archive. Never fails.

    Both run here one after the other, so that they never commit to the archive at once, and the session's entry is
    in plans/ before an archive copies it. Claude Code gives a plugin's SessionEnd hooks about 1.5 s in all, so this
    commits but never pushes: in branch storage the next publish (finish, set-type, save-retro) pushes it. An error
    goes to hone's error log."""
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        try:
            data = json.load(sys.stdin)
        except ValueError:
            data = {}
        cwd = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
        try:
            record_session(data, cwd)
        # A cost it lost must not keep a finished run from its archive.
        except (Exception, SystemExit) as error:  # noqa: BLE001
            errlog.record("hone auto", error, project=cwd)
        root = worktree_root(cwd)
        if plans_state(root / "plans") != "finished":
            return
        log = archive_dir(root) / "auto.log"
        dest = archive_run(root, "done")
        with open(log, "a", encoding="utf-8") as f:
            f.write(
                f"{datetime.now().astimezone().isoformat(timespec='seconds')} archived {dest.name}"
                f" from {root} (session {data.get('session_id')}, {data.get('reason')})\n"
            )
        storage.publish("archive", project_storage(root), f"archive: {dest.name} (auto)", root, push_now=False)
    # The hook must never fail the session end.
    except (Exception, SystemExit) as error:  # noqa: BLE001
        errlog.record("hone auto", error, project=cwd)


def covered_runs(archive):
    covered = set()
    for retro in sorted((archive / "retros").glob("*.md")):
        for match in re.finditer(r"^Runs covered:\s*(.+)$", retro.read_text(encoding="utf-8"), re.MULTILINE):
            covered.update(r.strip() for r in match.group(1).split(",") if r.strip())
    return covered


def all_runs(archive):
    runs_dir = archive / "runs"
    return sorted(p.name for p in runs_dir.iterdir() if (p / "run.json").exists()) if runs_dir.exists() else []


def cmd_pending(_args):
    archive = archive_dir()
    covered = covered_runs(archive)
    for run_id in all_runs(archive):
        if run_id not in covered:
            print(run_id)


def cmd_runs(args):
    archive = archive_dir()
    for run_id in all_runs(archive):
        run = json.loads((archive / "runs" / run_id / "run.json").read_text(encoding="utf-8"))
        if args.branch and run.get("branch") != args.branch:
            continue
        branch, status, plugin, prompts = (
            run.get(key, "?") for key in ("branch", "status", "plugin_version", "prompts_version")
        )
        print(f"{run_id}  {branch}  {status}  {run.get('task_type') or 'no type'}  plugin {plugin}  prompts {prompts}")


def cmd_set_type(args):
    """Set the task type of archived runs whose plan states none (plans written before the Type line)."""
    archive = archive_dir()
    for run_id in args.runs:
        path = run_dir(archive, run_id)
        run = json.loads((path / "run.json").read_text(encoding="utf-8"))
        run["task_type"] = args.type
        (path / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    publish_archive(f"Set the type of {len(args.runs)} runs", f"archive: {len(args.runs)} runs are {args.type}")
    print(f"{len(args.runs)} runs are now {args.type}.")


def print_prompt_sizes():
    print("\n## Prompt size\n")
    print("Words of the prompt files a run loads: the plugin's as installed, the project's in its working tree.\n")
    print("| Owner | File | Words |")
    print("|-------|------|-------|")
    total = 0
    owners = (("plugin", PLUGIN_ROOT, PLUGIN_PROMPTS), ("project", worktree_root(), PROJECT_PROMPTS))
    for owner, root, patterns in owners:
        for path in sorted({p for pattern in patterns for p in root.glob(pattern)}):
            words = len(path.read_text(encoding="utf-8").split())
            total += words
            print(f"| {owner} | {path.relative_to(root).as_posix()} | {words} |")
    print(f"| | Total | {total} |")


def measured_run(archive, run_id):
    """An archived run: what it was (run.json) and what it did and cost, measured now from its files."""
    path = run_dir(archive, run_id)
    run = json.loads((path / "run.json").read_text(encoding="utf-8"))
    events = read_events(path / "events.jsonl")
    sessions = read_sessions(path / SESSIONS)
    return run | measure_run(path, events) | {"sessions": measure_sessions(sessions, events) if sessions else None}


def cmd_summary(args):
    archive = archive_dir()
    run_ids = args.runs or [r for r in all_runs(archive) if r not in covered_runs(archive)]
    if not run_ids:
        print("No runs to summarise.")
        print_prompt_sizes()
        return
    runs = [measured_run(archive, r) for r in run_ids]

    print("## Runs\n")
    print(
        "| Run | Type | Status | Plugin | Project prompts | Steps | Fix rounds | Reviews | Blocking | Cleanup |"
        " Plan defects | Arbitrations | Escalations | Replans | Amendments | Stops |"
    )
    print(
        "|-----|------|--------|--------|-----------------|-------|------------|---------|----------|---------|"
        "--------------|--------------|-------------|---------|------------|-------|"
    )
    for run in runs:
        t = run["totals"]
        prompts = run["prompts_version"] + ("+dirty" if run.get("prompts_dirty") else "")
        print(
            f"| {run['run_id']} | {run.get('task_type') or '?'} | {run['status']} | {run.get('plugin_version', '?')}"
            f" | {prompts} | {t['steps']}"
            f" | {t['fix_rounds']} | {t['reviews']} | {t['blocking']} | {t['cleanup_found']} | {t['plan_defects']}"
            f" | {t['arbitrations']} | {t['escalations']} | {t['replans']} | {t['amendments']} | {t['stops']} |"
        )

    print("\n## By task type\n")
    print("Compare a metric only within a type: a removal goes wrong in other ways than a feature.\n")
    print(
        "| Type | Runs | Steps | Fix rounds per step | Blocking per review | Cleanup per review |"
        " Plan defects per step | Amendments per step | Output k per step |"
    )
    print(
        "|------|------|-------|---------------------|---------------------|--------------------|"
        "-----------------------|---------------------|-------------------|"
    )
    by_type = {}
    for run in runs:
        by_type.setdefault(run.get("task_type") or "?", []).append(run)
    for task_type, typed in sorted(by_type.items()):
        keys = ("steps", "fix_rounds", "reviews", "blocking", "cleanup_found", "plan_defects", "amendments")
        total = {k: sum(r["totals"][k] for r in typed) for k in keys}
        costed = [r for r in typed if r.get("events_with_usage")]
        costed_steps = sum(r["totals"]["steps"] for r in costed)
        output = (
            f"{sum(r['totals']['output_tokens'] for r in costed) / 1000 / costed_steps:.0f}"
            if costed_steps
            else "not logged"
        )
        steps, reviews = total["steps"] or 1, total["reviews"] or 1
        print(
            f"| {task_type} | {len(typed)} | {total['steps']} | {total['fix_rounds'] / steps:.2f}"
            f" | {total['blocking'] / reviews:.2f} | {total['cleanup_found'] / reviews:.2f}"
            f" | {total['plan_defects'] / steps:.2f} | {total['amendments'] / steps:.2f} | {output} |"
        )

    print("\n## Cost\n")
    print("Sub-agent time and tokens, summed over every coder, reviewer and arbiter of the run.\n")
    print("| Run | Models | Agent minutes | Minutes per step | Input k | Cache read k | Output k |")
    print("|-----|--------|---------------|------------------|---------|--------------|----------|")
    for run in runs:
        t = run["totals"]
        if not run.get("events_with_usage"):
            print(f"| {run['run_id']} | not logged | | | | | |")
            continue
        models = ", ".join(sorted({m for s in run["steps"].values() for m in s.get("models", [])}))
        minutes = t["seconds"] / 60
        per_step = minutes / t["steps"] if t["steps"] else 0
        print(
            f"| {run['run_id']} | {models} | {minutes:.0f} | {per_step:.1f} | {t['input_tokens'] / 1000:.0f}"
            f" | {t['cache_read_tokens'] / 1000:.0f} | {t['output_tokens'] / 1000:.0f} |"
        )

    print_agent_models(runs)
    print_tasks(runs)

    by_agent = {}
    for run in runs:
        for step in run["steps"].values():
            agent = coder_of(step.get("agent"))
            a = by_agent.setdefault(
                agent,
                {
                    "steps": 0,
                    "fix_rounds": 0,
                    "reviews": 0,
                    "blocking": 0,
                    "cleanup": 0,
                    "plan_defects": 0,
                    "arbitrations": 0,
                    "costed_steps": 0,
                    "seconds": 0,
                },
            )
            if run.get("events_with_usage"):
                a["costed_steps"] += 1
                a["seconds"] += step.get("seconds", 0)
            a["steps"] += 1
            a["fix_rounds"] += step["fix_rounds"]
            a["reviews"] += len(step["reviews"])
            a["blocking"] += sum(r["blocking"] for r in step["reviews"])
            a["cleanup"] += sum(r["cleanup"] for r in step["reviews"])
            a["plan_defects"] += step["plan_defects"]
            a["arbitrations"] += step["arbitrations"]

    print("\n## By agent\n")
    print(
        "| Agent | Steps | Fix rounds per step | Blocking per review | Cleanup per review | Plan defects |"
        " Arbitrations | Minutes per step |"
    )
    print(
        "|-------|-------|---------------------|---------------------|--------------------|--------------|"
        "--------------|------------------|"
    )
    for agent, a in sorted(by_agent.items()):
        per_step = a["fix_rounds"] / a["steps"] if a["steps"] else 0
        per_review_b = a["blocking"] / a["reviews"] if a["reviews"] else 0
        per_review_c = a["cleanup"] / a["reviews"] if a["reviews"] else 0
        minutes = f"{a['seconds'] / 60 / a['costed_steps']:.1f}" if a["costed_steps"] else "not logged"
        print(
            f"| {agent} | {a['steps']} | {per_step:.2f} | {per_review_b:.2f} | {per_review_c:.2f}"
            f" | {a['plan_defects']} | {a['arbitrations']} | {minutes} |"
        )

    print_sessions(runs)
    print_tools(runs)

    missing = [r["run_id"] for r in runs if not r.get("events_logged")]
    if missing:
        print(f"\nNo sub-agent events logged for: {', '.join(missing)} (hook not installed or not firing).")
    print_prompt_sizes()


def print_agent_models(runs):
    print("\n## Models by agent\n")
    print(
        "The models each sub-agent of the run ran on; the Sessions table has those of the sessions. A prompt change"
        " judged across runs in which its agent changed model is judged together with that change.\n"
    )
    print("| Run | Agent | Models |")
    print("|-----|-------|--------|")
    for run in runs:
        agent_models = run.get("agent_models") or {}
        if not agent_models:
            print(f"| {run['run_id']} | not logged | |")
        for agent, models in sorted(agent_models.items()):
            print(f"| {run['run_id']} | {agent} | {', '.join(sorted(models))} |")


def print_tasks(runs):
    print("\n## Cost by task\n")
    print(
        "The Cost table split by what each sub-agent was sent to do, per task. Fix, continued: a coder continued with"
        " SendMessage for its fix round. Review, again: a step's review after a fix round or an amendment.\n"
    )
    print("| Run | Task | Tasks | Turns per task | Input k per task | Cache read k per task | Output k per task |")
    print("|-----|------|-------|----------------|------------------|-----------------------|-------------------|")
    for run in runs:
        tasks = run.get("tasks") or {}
        order = [k for k in TASK_ORDER if k in tasks] + sorted(k for k in tasks if k not in TASK_ORDER)
        for task in order:
            sums, n = tasks[task], tasks[task]["tasks"]
            print(
                f"| {run['run_id']} | {task} | {n} | {sums['turns'] / n:.1f} | {sums['input_tokens'] / 1000 / n:.0f}"
                f" | {sums['cache_read_tokens'] / 1000 / n:.0f} | {sums['output_tokens'] / 1000 / n:.1f} |"
            )


def session_row(run_id, part, count, sums):
    models = ", ".join(sorted(sums["models"])) or "?"
    return (
        f"| {run_id} | {part} | {count} | {models} | {sums['turns']} | {sums['max_context'] / 1000:.0f}"
        f" | {sums['input_tokens'] / 1000:.0f} | {sums['cache_read_tokens'] / 1000:.0f}"
        f" | {sums['output_tokens'] / 1000:.0f} |"
    )


def print_sessions(runs):
    print("\n## Sessions\n")
    print(
        "Every session of the run, from the transcripts: the main conversation of each phase, and all their"
        " sub-agents. Development's not in events: sub-agents of /hone:development the Cost table misses, launched"
        " outside the orchestrator's templates or while its hook was missing. Architect: exploring, until its first"
        " write of the plan; writing and checking, from there on (the self-check and the user's review included), a"
        " split of the architect row above. Max context: the largest prompt of one turn.\n"
    )
    print("| Run | Part | Count | Models | Turns | Max context k | Input k | Cache read k | Output k |")
    print("|-----|------|-------|--------|-------|---------------|---------|--------------|----------|")
    for run in runs:
        measured = run.get("sessions")
        if not measured:
            print(f"| {run['run_id']} | not logged | | | | | | | |")
            continue
        total = new_session_sums()
        kinds = measured["kinds"]
        order = [k for k in SESSION_ORDER if k in kinds] + sorted(k for k in kinds if k not in SESSION_ORDER)
        phases = measured.get("phases") or {}
        for kind in order:
            print(session_row(run["run_id"], kind, kinds[kind]["sessions"], kinds[kind]))
            for part in (p for p in phases if p.startswith(f"{kind}: ")):
                print(session_row(run["run_id"], part, phases[part]["sessions"], phases[part]))
        parts = (("sub-agents", measured["subagents"]), ("of them development's not in events", measured["unlogged"]))
        for part, sums in parts:
            if sums["sessions"]:
                print(session_row(run["run_id"], part, sums["sessions"], sums))
        for sums in list(kinds.values()) + [measured["subagents"]]:
            for key in SESSION_KEYS:
                total[key] += sums[key]
            total["max_context"] = max(total["max_context"], sums["max_context"])
            total["models"] += [m for m in sums["models"] if m not in total["models"]]
        print(session_row(run["run_id"], "total", sum(k["sessions"] for k in kinds.values()), total))


def by_count(counts):
    return ", ".join(f"{kind} {n}" for kind, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))) or "none"


def print_tools(runs):
    print("\n## Tools\n")
    print(
        "The sub-agents' tool calls, from their transcripts. Polls: sleep and wait loops. Repeated: a command one agent"
        " ran 3 or more times. Slow: 60 s to 10 min from a command's call to its result. Waits: a call that took"
        " longer than the Bash tool's 10 min limit allows, so it waited for your approval or while the machine slept;"
        " its time is left out of Agent minutes.\n"
    )
    print(
        "| Run | Sub-agents | Calls | Failed | Failures by kind | Polls | Repeated | Slow | Waits | Results k chars |"
    )
    print(
        "|-----|------------|-------|--------|------------------|-------|----------|------|-------|-----------------|"
    )
    by_agent = {}
    for run in runs:
        total = new_tools()
        for agent, tools in run["tools"].items():
            located = {
                field: [{**item, "run": run["run_id"]} for item in tools[field]]
                for field in ("repeated", "slow", "waits", "reads")
            }
            add_tools(total, tools)
            add_tools(by_agent.setdefault(agent, new_tools()), tools | located)
        if not total["agents"]:
            print(f"| {run['run_id']} | not logged | | | | | | | | |")
            continue
        print(
            f"| {run['run_id']} | {total['agents']} | {total['calls']} | {sum(total['failed'].values())}"
            f" | {by_count(total['failed'])} | {total['polls']} | {len(total['repeated'])} | {len(total['slow'])}"
            f" | {len(total['waits'])} | {chars_by_tool(total['result_chars'])} |"
        )
    if not by_agent:
        return

    print(
        "\n| Agent | Sub-agents | Calls per sub-agent | Failed | Failures by kind | Polls | Repeated | Slow | Waits |"
        " Results k chars per sub-agent |"
    )
    print(
        "|-------|------------|---------------------|--------|------------------|-------|----------|------|-------|"
        "-------------------------------|"
    )
    for agent, a in sorted(by_agent.items()):
        per_agent = {tool: chars / a["agents"] for tool, chars in a["result_chars"].items()}
        print(
            f"| {agent} | {a['agents']} | {a['calls'] / a['agents']:.1f} | {sum(a['failed'].values())}"
            f" | {by_count(a['failed'])} | {a['polls']} | {len(a['repeated'])} | {len(a['slow'])} | {len(a['waits'])}"
            f" | {chars_by_tool(per_agent)} |"
        )

    most_read = {}
    for a in by_agent.values():
        for item in a["reads"]:
            times, chars = most_read.get((item["run"], item["file"]), (0, 0))
            most_read[(item["run"], item["file"])] = (times + item["times"], chars + item["chars"])
    if most_read:
        print("\nFiles read most (each sub-agent keeps its top 5, so these are lower bounds):\n")
    for (run_id, file), (times, chars) in sorted(most_read.items(), key=lambda kv: -kv[1][1])[:10]:
        print(f"- {chars / 1000:.0f} k chars in {times} reads in {run_id}: `{file}`")

    repeated = sorted(
        ((item, agent) for agent, a in by_agent.items() for item in a["repeated"]), key=lambda x: -x[0]["times"]
    )
    slow = sorted(
        ((item, agent) for agent, a in by_agent.items() for item in a["slow"]), key=lambda x: -x[0]["seconds"]
    )
    if repeated or slow:
        print("\nCommands to look at:\n")
    for item, agent in repeated[:5]:
        print(f"- {item['times']}x by {agent} in {item['run']} {item['step']}: `{item['command']}`")
    for item, agent in slow[:5]:
        print(f"- {item['seconds']} s by {agent} in {item['run']} {item['step']}: `{item['command']}`")


def chars_by_tool(chars):
    """Characters of tool results put into the context, in thousands, the largest tools first."""
    ranked = sorted(chars.items(), key=lambda kv: (-kv[1], kv[0]))
    return ", ".join(f"{tool} {n / 1000:.0f}" for tool, n in ranked[:4]) or "not logged"


def coder_of(agent):
    """The coder of a step: the agent_type its coder events carry (`hone:coder`, `coder-db`), or, for a step without
    events, the agent its plan cell names first (a cell may read "`hone:coder` / api; review `hone:code-reviewer`")."""
    text = (agent or "").strip()
    quoted = re.search(r"`([^`]+)`", text)
    if quoted:
        return quoted.group(1)
    first = re.match(r"[\w:.-]+", text)
    return first.group() if first else "?"


def run_dir(archive, run_id):
    if not re.fullmatch(r"[\w.-]+", run_id) or run_id.startswith("."):
        raise SystemExit(f"Not a run id: {run_id}")
    path = archive / "runs" / run_id
    if not path.is_dir():
        raise SystemExit(f"No archived run {run_id}. `hone runs` lists the archived runs.")
    return path


def cmd_show(args):
    if args.file not in SHOWABLE:
        raise SystemExit(f"FILE must be one of: {', '.join(SHOWABLE)}")
    path = run_dir(archive_dir(), args.run) / args.file
    if not path.exists():
        raise SystemExit(f"Run {args.run} has no {args.file}.")
    sys.stdout.write(path.read_text(encoding="utf-8"))


def retro_file(date=None):
    """The stored retro report of DATE, or the latest one; None when there is none."""
    retros = sorted((archive_dir() / "retros").glob("*.md"))
    if date:
        retros = [r for r in retros if r.stem == date]
    return retros[-1] if retros else None


def cmd_retro(args):
    retro = retro_file(args.date)
    if not retro:
        print(f"No retro for {args.date}." if args.date else "No retro yet.")
        return
    sys.stdout.write(retro.read_text(encoding="utf-8"))


def cmd_retro_page(args):
    retro = retro_file(args.date)
    if not retro:
        raise SystemExit(f"No retro for {args.date}." if args.date else "No retro yet.")
    # Outside the repository by default, so that the page never ends up in a commit of the project.
    default = Path(tempfile.gettempdir()) / f"hone-retro-{storage.repo_key()}-{retro.stem}.html"
    out = Path(args.out) if args.out else default
    out.parent.mkdir(parents=True, exist_ok=True)
    page = retro_page(retro.read_text(encoding="utf-8"), retro.stem, storage.repo_name())
    out.write_text(page, encoding="utf-8")
    print(out.resolve())


def cmd_save_retro(args):
    source = Path(args.file)
    if not source.is_file():
        raise SystemExit(f"No file {source}.")
    date = args.date or f"{datetime.now():%Y-%m-%d}"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise SystemExit(f"DATE must be YYYY-MM-DD, not {date}.")
    text = source.read_text(encoding="utf-8")
    if not re.search(r"^Runs covered:\s*\S", text, re.MULTILINE):
        raise SystemExit("The report has no 'Runs covered: <run_id>, ...' line; the runs would stay pending.")
    if not re.search(r"^Audit covered:\s*\S", text, re.MULTILINE):
        raise SystemExit(
            "The report has no 'Audit covered: <audit file>, RF-<n>' line (or 'none');"
            " the next retro would review the same audit again."
        )
    archive = archive_dir()
    retros = archive / "retros"
    retros.mkdir(parents=True, exist_ok=True)
    (retros / f"{date}.md").write_text(text, encoding="utf-8")
    source.unlink()
    publish_archive(f"Saved retro {date}", f"retro: {date}")
    print(f"Saved retro {date}; {source} removed.")
