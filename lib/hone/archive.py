"""Archive /hone:development runs: plans/ into the store at its finish, run.json, the run commands (`hone start`,
`finish`, `auto`, `pending`, `runs`, `set-type`, `show`). hone.metrics measures a run from its files, hone.summary
prints the measures for /hone:retro, and hone.retro keeps the retro reports.

The archive is a store of hone.storage, outside every checkout of the code, so every worktree of the repository
shares it and code searches do not walk into it. Its path contains "hone-archive": that is how the guard hook
recognises it. Agents never touch it directly (hooks/guard_archive.py blocks them); /hone:retro reaches it through
the `hone` command, whose commands never print its path, except `hone archive-path`, which is for the user.

  runs/<run_id>/   requirements.md, implementation-plan.md, overview.md, progress.md, events.jsonl (each event with its
                   cost), sessions.json (what each session of the run cost, its sub-agents included), run.json (what the
                   run was: branch, task type, plugin versions, prompt version). What it did and cost is not stored:
                   hone.metrics measures it from the other files on every call, so a fix to the metrics applies to
                   every run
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
from datetime import datetime
from pathlib import Path

from hone import config, errlog, metrics, plandoc, repos, storage
from hone.transcript import measure_session, session_kind

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
NOTES = "architect-notes.md"  # /hone:architect: what it found and decided, kept on disk as it explores
# hone:plan-arbiter: steps added to the plan during the run. The plan itself never changes once it runs: its hash is
# the run's identity, stamped on every event.
ADDED_STEPS = "added-steps.md"
OVERVIEW = "overview.md"  # /hone:architect with `overview` on: the plan in plain words, for the team
PLAN_FILES = ("requirements.md", NOTES, "implementation-plan.md", OVERVIEW, "progress.md", ADDED_STEPS)
SESSIONS = "sessions.json"  # hooks/log_session.py: what each session of the run cost
REVIEWED = "reviewed.json"  # hone brief: the tree each step's last review saw
RUN_STATE = ("events.jsonl", SESSIONS, REVIEWED, ".archived")  # what the hooks and the archive write in plans/
SHOWABLE = PLAN_FILES + ("events.jsonl", SESSIONS, "run.json")
SETTLED = ("done", "left")  # the statuses of a step that needs no more work: the user decided to leave the second
RETRO_AFTER = 10  # runs since the last retro: enough for a defect to recur and for earlier changes to get a verdict
NOT_A_RUN = {"retro", "audit", "init", "doctor"}  # sessions of these skills are never a run's
RUN_STARTERS = {"requirements", "architect"}  # the sessions recorded before a run has a plan
# The task types a plan states in its header (skills/architect); metrics compare only within one type.
TASK_TYPES = ("feature", "change", "fix", "removal", "refactor")


# What /hone:development appends to the overview before it archives the run (docs/overview-format.md).
AFTER_RUN = "## What changed against the plan"
# The IDs hone's documents give their items: requirements, criteria, assumptions, constraints and decisions, and what a
# run adds. An ID with another prefix is the project's own (a tracker's), and its developers know it.
HONE_IDS = {"REQ", "AC", "A", "C", "D", "P", "AM", "CL", "F", "RP"}

# What finish says of the extra steps the user asks for after the report: record_event adds them to the archived run.
LATER_STEPS = (
    "Extra steps run after this reach the archived run by themselves: their reports, plans/progress.md and "
    "plans/overview.md."
)


# ---------------------------------------------------------------- git and paths


def git(*args, cwd=None):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    return result.stdout.strip() if result.returncode == 0 else ""


def worktree_root(cwd=None):
    """The work tree of the project at CWD: the main repository's, also from inside one of its git submodules."""
    return repos.main_root(cwd) or Path(cwd or os.getcwd())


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


def versions_of(events):
    """The plugin versions that ran EVENTS, in order, as run.json names them: "0.28.0, 0.29.0" for a run that went on
    after an update. "unknown" stands for events logged before the hook recorded the version."""
    return ", ".join(dict.fromkeys(ev.get("plugin_version") or "unknown" for ev in events))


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
    running   a plan with steps not done, or with a gap in the tests still open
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
    return "finished" if all_steps_settled(plans) and not open_test_gaps(plans) else "running"


def open_test_gaps(plans):
    """The cleanup items of the run in PLANS that are gaps in its tests and still open."""
    # hone.progress imports hone.brief, which imports this module.
    from hone import progress

    return progress.open_test_gaps("\n".join(plandoc.read_lines(plans / "progress.md")))


# ---------------------------------------------------------------- markdown parsing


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
    turn) to the archived run, with plans/progress.md and plans/overview.md as they are now: there only for a session the run already holds,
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
    later_edits_into(plans, run)
    # Committed, not pushed: a hook keeps the session waiting, and the next publish of the archive pushes it.
    storage.publish("archive", project_storage(root), f"archive: {run_id} sessions", root, push_now=False)


def remind_once(data, project):
    """The reminder of an audit and a retro (retro_reminder) for the user of the session of a Stop hook's input DATA;
    "" when none is due, and after the first time for each archived run. The hook shows it, not `hone finish`: the
    orchestrator left out its line on a retro in about one session of three."""
    plans, path = Path(project) / "plans", data.get("transcript_path") or ""
    if not path or not plans.is_dir() or plans_state(plans) != "archived":
        return ""
    marker = archived_marker(plans)
    if marker.get("reminded") or session_kind(path) in NOT_A_RUN:
        return ""
    root = worktree_root(project)
    reminder = retro_reminder(archive_dir(root), root)
    if reminder:
        file = plans / ".archived"
        archived_at = file.stat()  # written_before_archive compares with it
        file.write_text(json.dumps(marker | {"reminded": True}) + "\n", encoding="utf-8")
        os.utime(file, ns=(archived_at.st_atime_ns, archived_at.st_mtime_ns))
    return reminder


def due_reminder(project):
    """The reminder of an audit and a retro for the user who starts a task in PROJECT; "" when none is due. A project
    without an archive gets none, and no archive either."""
    root = worktree_root(project)
    store = storage.existing("archive", project_storage(root), root)
    return retro_reminder(store, root) if store else ""


def record_event(event, project):
    """Add a sub-agent's event, which the SubagentStop hook has just written to plans/events.jsonl, to its archived run
    when the run is archived already: the extra steps the user asks for after the report run then. plans/progress.md and
    plans/overview.md, which tell of those steps, go along as they are now (the orchestrator's turns copy their later
    edits).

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
    record = json.loads((run / "run.json").read_text(encoding="utf-8"))
    versions = record.get("plugin_version", "unknown").split(", ")
    if event["plugin_version"] not in versions:  # the plugin was updated between the report and the extra step
        write_run(run / "run.json", record | {"plugin_version": ", ".join([*versions, event["plugin_version"]])})
    later_edits_into(plans, run)
    # Committed, not pushed: a hook keeps the session waiting, and the next publish of the archive pushes it.
    storage.publish("archive", project_storage(root), f"archive: {run_id} events", root, push_now=False)


def write_run(path, run):
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def later_edits_into(plans, run):
    """Copy the files that the extra steps after the report change to the archived RUN they belong to."""
    for name in ("progress.md", OVERVIEW):
        if (plans / name).exists():
            shutil.copy2(plans / name, run / name)


def plan_type(plans):
    """The task type the plan states in its header line `- Type: <type>`, or "" when it states none."""
    plan = (plans / "implementation-plan.md").read_text(encoding="utf-8")
    match = re.search(r"^- Type:\s*`?(\w+)", plan, re.MULTILINE)
    return match.group(1).lower() if match and match.group(1).lower() in TASK_TYPES else ""


def build_run(plans, run_id, status, events):
    """What a run was, for run.json: what it did and cost is metrics.measure_run's, from the archived files.

    Its prompts come from two owners: the plugin (plugin_version, every version that ran one of its EVENTS; the
    current one when it has none) and the project (prompts_version, the project's last commit that touched .claude/ or
    CLAUDE.md, and prompts_dirty)."""
    root = plans.parent
    return {
        "run_id": run_id,
        "plan_sha": plan_sha(plans),
        "task_type": plan_type(plans),
        "status": status,
        "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "branch": git("rev-parse", "--abbrev-ref", "HEAD", cwd=root),
        "plugin_version": versions_of(events) or plugin_version(),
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
    run = build_run(plans, run_id, status, events)
    for name in PLAN_FILES + (SESSIONS,):
        if (plans / name).exists():
            shutil.copy2(plans / name, dest / name)
    with open(dest / "events.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in events)
    (plans / "events.jsonl").unlink(missing_ok=True)  # the next run starts a fresh log
    (plans / REVIEWED).unlink(missing_ok=True)
    (plans / SESSIONS).unlink(missing_ok=True)  # the hook adds the rest of this run's sessions to the archived copy
    write_run(dest / "run.json", run)
    (plans / ".archived").write_text(json.dumps({"plan_sha": sha, "run_id": run_id}) + "\n", encoding="utf-8")
    return dest


def internal_ids(plans, text):
    """The IDs in TEXT that only hone's documents define: those of the plan, the requirements and progress.md, and the
    run's step ids. Its readers, the project's developers, have none of these documents at hand."""
    documents = [plandoc.read_lines(plans / name) for name in PLAN_FILES if name != OVERVIEW]
    defined = {ident for lines in documents for ident in plandoc.items(lines)}
    # Items are often named without their part: AM-1 for the rows AM-1.1 and AM-1.2.
    defined |= {ident.split(".")[0] for ident in defined}
    known = {ident for ident in defined if ident.split("-")[0] in HONE_IDS}
    progress = (plans / "progress.md").read_text(encoding="utf-8") if (plans / "progress.md").exists() else ""
    known |= {metrics.step_key(row.get("Step")) for row in metrics.table_with(progress, "Step", "Status")} - {"?"}
    words = re.findall(r"(?<![\w-])[A-Z][\w-]*(?:\.\d+)?(?![\w-])", text)
    return [word for word in dict.fromkeys(words) if word in known]


def overview_problem(plans):
    """Why plans/overview.md is not ready for the archive of a finished run, or "" when it is, or when there is none."""
    lines = plandoc.read_lines(plans / OVERVIEW)
    if not lines:
        return ""
    start = next((i for i, line in enumerate(lines) if line.strip() == AFTER_RUN), None)
    if start is None:
        return f'plans/{OVERVIEW} has no section "{AFTER_RUN}"'
    ids = internal_ids(plans, "\n".join(lines[start + 1 :]))
    if ids:
        return f'the section "{AFTER_RUN}" of plans/{OVERVIEW} names {", ".join(ids)}, ids its readers do not know'
    return ""


def cmd_finish(args):
    root = worktree_root()
    plans = root / "plans"
    if not (plans / "implementation-plan.md").exists():
        raise SystemExit(f"No plan at {plans / 'implementation-plan.md'}.")
    marker = archived_marker(plans)
    if marker.get("plan_sha") == plan_sha(plans) and not args.force:
        print(f"Already archived as {marker.get('run_id')}; nothing to do (--force archives it again). {LATER_STEPS}")
        return
    waiting = unsettled_steps(plans) if args.status == "done" else []
    if waiting:
        raise SystemExit(
            f"Not archived: {', '.join(f'{step} is {status}' for step, status in waiting)} in plans/progress.md. A step"
            " that a review approved: stage it and record it `done` (/hone:development 2.5). Any other: finish it, or"
            " record it `left` when the user decided so. Then run `hone finish --status done` again."
        )
    gaps = open_test_gaps(plans) if args.status == "done" else []
    if gaps:
        raise SystemExit(
            f"Not archived: {', '.join(gaps)} in the Cleanup table of plans/progress.md: open gaps in the tests. Close"
            " them in a cleanup round of their package's last step (/hone:development 2.8), then run"
            " `hone finish --status done` again."
        )
    problem = overview_problem(plans) if args.status == "done" else ""
    if problem:
        raise SystemExit(
            f"Not archived: {problem}. Write the section as {PLUGIN_ROOT / 'docs' / 'overview-format.md'} says (its Rules"
            " and After the run), then run `hone finish --status done` again."
        )
    dest = archive_run(root, args.status)
    publish_archive(f"Archived as {dest.name}", f"archive: {dest.name} ({args.status})", root)
    print(f"Archived as {dest.name}. {LATER_STEPS}")
    print("\n".join(run_card(archive_dir(root), dest.name)))
    if args.status == "done" and config.load(root)["found_items"] == "fix":
        # hone.progress imports hone.brief, which imports this module.
        from hone import progress

        for line in progress.found_lines("\n".join(plandoc.read_lines(plans / "progress.md"))):
            print(line)


def gate_findings(run):
    """What the project's gates found in RUN, for its card; "" in a run without them."""
    return "".join(
        f" {metrics.counted(sums['blocking'], 'blocking finding')} at the gate {status},"
        for status, sums in (run.get("gates") or {}).items()
    )


def run_card(archive, run_id):
    """A few lines on what the run did and cost, for the user at the end of the run."""
    run = measured_run(archive, run_id)
    t = run["totals"]
    lines = [
        (
            f"This run: {metrics.counted(t['steps'], 'step')}, {metrics.counted(t['fix_rounds'], 'fix round')},"
            f" {metrics.counted(t['blocking'], 'blocking review finding')},"
            f"{gate_findings(run)}"
            f" {metrics.counted(t['amendments'], 'plan amendment')}."
        )
    ]
    if run.get("events_with_usage"):
        read_in = t["input_tokens"] + t["cache_read_tokens"]
        cached = f", {t['cache_read_tokens'] / read_in:.0%} of them cache reads" if read_in else ""
        lines.append(
            f"Sub-agents: {t['seconds'] / 60:.0f} min, {metrics.tokens(t['output_tokens'])} output and"
            f" {metrics.tokens(read_in)} input tokens{cached}."
        )
    else:
        lines.append("Sub-agents: time and tokens not logged.")
    return lines + ["`hone summary` compares runs."]


def retro_reminder(archive, root):
    """A line that says it is time for an audit and a retro, once RETRO_AFTER runs wait for one; "" before that. The
    audit comes first, because the retro reads its findings; one that no retro has covered yet is still to be read."""
    covered = covered_runs(archive)
    pending = len([run_id for run_id in all_runs(archive) if run_id not in covered])
    if pending < RETRO_AFTER:
        return ""
    try:
        audits = storage.existing("audit", project_storage(root), root)
    except storage.GitError:  # then ask for one: the reminder is worth more than its detail
        audits = None
    latest = max((path.name for path in audits.glob("audit-*.md")), default="") if audits else ""
    waiting = (
        f"Time for a retro: {pending} runs since the last one." if covered else f"{pending} runs and no retro yet."
    )
    if latest and latest not in covered_audits(archive):
        return f"{waiting} Run /hone:retro in a new session: it turns these runs and {latest} into prompt fixes."
    return (
        f"{waiting} Run /hone:audit, then /hone:retro, each in a new session: the audit finds what the reviews missed,"
        " and the retro turns it and these runs into prompt fixes."
    )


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
        rows = metrics.table_with((plans / "progress.md").read_text(encoding="utf-8"), "Step", "Status")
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


def step_statuses(plans):
    """The steps of the run in PLANS, each with its status: the first word of the cell, as the check of the file reads
    it, so "left: not worth it" is left."""
    rows = metrics.table_with("\n".join(plandoc.read_lines(plans / "progress.md")), "Step", "Status")
    return [(row["Step"].strip("`* "), re.split(r"\W", row.get("Status", "").strip("`* ").lower())[0]) for row in rows]


def unsettled_steps(plans):
    """The steps of the run in PLANS that wait for work, with their statuses: neither `done` nor `left`."""
    return [
        (step, f"`{status}`" if status else "without a status")
        for step, status in step_statuses(plans)
        if status not in SETTLED
    ]


def all_steps_settled(plans):
    """Whether no step of the run in PLANS waits for work: each is `done`, or `left` by the user's decision."""
    return bool(step_statuses(plans)) and not unsettled_steps(plans)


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
        if not Path(cwd).is_dir():  # the work tree was removed before its session ended, and its plans/ with it
            return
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


def covered_audits(archive):
    """The names of the audits that a retro has reviewed: its line "Audit covered: <file>, RF-<n>"."""
    covered = set()
    for retro in (archive / "retros").glob("*.md"):
        covered.update(
            re.findall(r"^Audit covered:.*?(audit-[\w.-]+\.md)", retro.read_text(encoding="utf-8"), re.MULTILINE)
        )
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


def release(version):
    """The numbers of a plugin version, "0.34.1+abc1234" as (0, 34, 1); None when it does not start with them."""
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    return tuple(int(part) for part in match.groups()) if match else None


def kept_versions():
    """The folders of the plugin's versions on this machine, by release: Claude Code installs each version beside the
    earlier ones and deletes an old one 14 days after its update. A development checkout has only itself."""
    installed = release(plugin_version())
    if not installed or release(PLUGIN_ROOT.name) != installed:
        return {installed: PLUGIN_ROOT} if installed else {}
    found = {release(path.name): path for path in PLUGIN_ROOT.parent.iterdir() if path.is_dir()}
    return {number: found[number] for number in sorted(filter(None, found))} | {installed: PLUGIN_ROOT}


def flat(text):
    return " ".join(text.casefold().split())


def versions_holding(file, text):
    """Which of the kept versions have TEXT in FILE, by release: {(0, 34, 1): True, ...}, oldest first. Line breaks,
    indentation and capitals do not count: an edit nearby wraps a paragraph anew or moves the start of a sentence."""
    wanted, holding = flat(text), {}
    for number, root in kept_versions().items():
        try:
            holding[number] = wanted in flat((root / file).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):  # the file came later, or the version is half deleted
            holding[number] = False
    return holding


def holds(version, holding):
    """Whether the plugin VERSION of a run had the text: a version that is not kept had it when the kept ones before and
    after it have it, and one newer than the installed (a teammate's run) when the installed has it. A checkout with
    uncommitted changes, an unknown version, or one older than every kept one proves nothing."""
    number = release(version)
    if not number or version.endswith("-dirty"):
        return False
    before = [held for kept, held in holding.items() if kept <= number]
    after = [held for kept, held in holding.items() if kept >= number]
    return bool(before and before[-1] and (not after or after[0]))


def cmd_runs(args):
    holding = None
    if args.holding:
        text = sys.stdin.read()
        if not text.strip():
            raise SystemExit("hone runs --holding reads the text of the rule on stdin.")
        holding = versions_holding(args.holding, text)
        if not holding or not list(holding.values())[-1]:
            raise SystemExit(f"The installed hone does not have this text in {args.holding}: copy it from that file.")
        names = [".".join(map(str, number)) for number, held in holding.items() if held]
        print(f"{args.holding} has the text in hone {', '.join(names)}, of the {len(holding)} versions kept here.")
    archive = archive_dir()
    for run_id in all_runs(archive):
        run = json.loads((archive / "runs" / run_id / "run.json").read_text(encoding="utf-8"))
        if args.branch and run.get("branch") != args.branch:
            continue
        branch, status, plugin, prompts = (
            run.get(key, "?") for key in ("branch", "status", "plugin_version", "prompts_version")
        )
        if holding and not all(holds(version, holding) for version in plugin.split(", ")):
            continue
        print(f"{run_id}  {branch}  {status}  {run.get('task_type') or 'no type'}  plugin {plugin}  prompts {prompts}")


def cmd_set_type(args):
    """Set the task type of archived runs whose plan states none (plans written before the Type line)."""
    archive = archive_dir()
    for run_id in args.runs:
        path = run_dir(archive, run_id)
        run = json.loads((path / "run.json").read_text(encoding="utf-8"))
        run["task_type"] = args.type
        write_run(path / "run.json", run)
    publish_archive(f"Set the type of {len(args.runs)} runs", f"archive: {len(args.runs)} runs are {args.type}")
    print(f"{len(args.runs)} runs are now {args.type}.")


def measured_run(archive, run_id):
    """An archived run: what it was (run.json) and what it did and cost, measured now from its files."""
    path = run_dir(archive, run_id)
    run = json.loads((path / "run.json").read_text(encoding="utf-8"))
    events = read_events(path / "events.jsonl")
    sessions = read_sessions(path / SESSIONS)
    return (
        run
        | metrics.measure_run(path, events)
        | {"sessions": metrics.measure_sessions(sessions, events) if sessions else None}
    )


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
