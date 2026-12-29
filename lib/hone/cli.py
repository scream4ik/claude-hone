"""The `hone` command: the project's configuration, the run archive and the audit store.

  hone config                      the project's .claude/hone.json with every default filled in, and what it needs
  hone archive-path                print the archive directory (for the user; agents use the commands below)
  hone start                       before a new task: clear plans/ of the last run once it is archived (archiving a
                                   finished one first); fails while a run is unfinished
  hone finish --status STATUS      archive the run in plans/ (STATUS: done | abandoned)
  hone auto                        SessionEnd hook: archive the run if every step is done and it is not archived yet;
                                   reads the hook input on stdin, never fails
  hone changes [--staged | --all]  the work in the main repository and in its git submodules, each path relative to
                                   the main repository: unstaged and untracked files (default), staged ones, or every
                                   line of `git status --porcelain` (--all)
  hone stage PATH ...              `git add` each path (relative to the main repository) in the repository that owns
                                   it, a git submodule's included
  hone progress ENTRY ...          record what happened in a run in plans/progress.md (S1=done, CL-2=fixed; longer
                                   entries on stdin: notes, cleanup and found items, amendments, stops); with no
                                   entry it lists them
  hone check-plan                 the mechanical items of the architect's self-check on plans/implementation-plan.md
  hone pending                     list archived runs that no retro covers yet
  hone brief KIND STEP [--package NAME]
                                   what one sub-agent of /hone:development needs for STEP of the run in plans/
                                   (KIND: implement | fix | review): its rules, the parts of the plan and the
                                   requirements the step needs, its amendments and open cleanup items, earlier reports
  hone runs [--branch BRANCH] [--holding FILE]
                                   list every archived run (or those of BRANCH); --holding: only those on versions of
                                   hone whose FILE (agents/coder.md) has the text on stdin, a rule to judge
  hone set-type TYPE RUN_ID ...    set the task type of runs whose plan has no Type line
  hone summary [RUN_ID ...]        metrics and cost of the given runs (default: pending) and the size of the prompt
                                   files, as Markdown
  hone show RUN_ID FILE            print one file of an archived run (progress.md, events.jsonl, sessions.json, ...)
  hone evidence RUN_ID             the problems the sub-agents of an archived run reported, step by step, without the
                                   rest of their reports: what /hone:retro reads instead of events.jsonl
  hone retro [DATE | --history]    print the latest retro report, or the one of DATE; --history: what every retro
                                   proposed, for which problem, and the marks the next one gave it, in short
  hone retro-page [DATE] [--out F] write the latest retro report (or the one of DATE) as a web page and print its path;
                                   by default in the system's temporary directory, outside the repository
  hone save-retro FILE [--date D]  move a retro report into the archive (replaces the one of DATE)
  hone audit-dir                   print the audit directory, creating it
  hone audit-publish -m MESSAGE    commit everything new in the audit directory (and push it in branch storage)
  hone import-storage SOURCE       copy the runs, retros and audits of the SOURCE store into the project's store:
                                   local | branch after `storage` in .claude/hone.json changed, or the folder of a
                                   local store, ~/.hone/<repo>-<hash>, such as the one of the project before it moved
  hone publish                     commit what is new in the stores and push them (branch storage): what a SessionEnd
                                   archive left unpushed, or a publish that failed
  hone doctor                      check that hone can do its work here, and say how to fix what it cannot
  hone issue-url                   a link that opens an issue in the hone repository with the text on stdin ("# <title>",
                                   then its body) and hone's version; refuses text that names the project

An error the hooks or `hone auto` would keep to themselves goes to ~/.hone/errors.log; `hone doctor` reports it.
"""

import argparse
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

from hone import (
    archive,
    brief,
    config,
    doctor,
    errlog,
    evidence,
    gates,
    issue,
    plancheck,
    record,
    repos,
    retro,
    storage,
    summary,
)

# What a sandbox refusal looks like. hone writes its stores outside the project, commits through the repository's
# .git/worktrees and pushes, so it runs outside the sandbox through one exclusion (allowWrite does not reach
# .git/worktrees). The exclusion leaves a command inside the sandbox when it is joined with others.
SANDBOX_DENIAL = "Operation not permitted"
SANDBOX_KEPT = "Nothing is lost: whatever hone wrote before the refusal is committed the next time it writes the store."


def sandbox_fix(argv):
    """How to get past a sandbox refusal of the hone command ARGV: add the exclusion or, when the project's settings
    already have it, run the command on its own."""
    command = shlex.join(["hone", *argv])
    excluded = doctor.read_settings(archive.worktree_root())["excluded"]
    form = next((form for form in doctor.SANDBOX_FORMS if form in excluded), doctor.SANDBOX_FORMS[0])
    if form in excluded:
        return (
            f'Claude Code\'s sandbox blocked hone, though "{form}" is in sandbox.excludedCommands: the exclusion does\n'
            "not cover a command joined with others: `cd <folder> && hone ...`, `hone ...; echo $?`, or a file written\n"
            "before it in the same call. Run hone again as a Bash command of its own, exactly as below, with the sandbox\n"
            "left on (if the shell is not in the project, cd there in a call of its own first):\n\n"
            f"  {command}\n\n{SANDBOX_KEPT}"
        )
    return (
        f'Claude Code\'s sandbox blocked hone. Let hone run outside it: add "{form}" to sandbox.excludedCommands in\n'
        '.claude/settings.json or .claude/settings.local.json (a bare "hone" matches only `hone` alone):\n'
        f'\n  {{ "sandbox": {{ "excludedCommands": ["{form}"] }} }}\n\n'
        "Then run the command again as a Bash command of its own: the exclusion does not cover a command joined\n"
        f"with others, such as `cd <folder> && hone ...`.\n\n  {command}\n\n{SANDBOX_KEPT}"
    )


def cmd_config(_args):
    root = archive.worktree_root()
    try:
        cfg = config.load(root)
    except config.ConfigError as error:
        raise SystemExit(str(error))
    for package in cfg["packages"]:
        # The repository that owns the package: "." for the main one, else the path of its git submodule.
        try:
            package["git_root"] = repos.git_root(root, package["path"])
        except repos.NestedSubmodule as error:
            raise SystemExit(str(error))
    print(json.dumps(cfg, indent=2, ensure_ascii=False))
    if not config.config_path(root).exists():
        print(
            "\nNo .claude/hone.json: these are the defaults, the whole repository as one package with no skill and no"
            "\nchecks. /hone:init writes a configuration with the project's packages, their skills and check commands."
        )
    rules = gates.rules(cfg["packages"])
    if rules:
        print(f"\n{rules}", end="")
    missing = [name for name, present in config.project_agents(root).items() if not present]
    if missing:
        print(f"\nNamed in the configuration but missing from the project's .claude/: {', '.join(missing)}")


def cmd_changes(args):
    root = archive.worktree_root()
    mode = "staged" if args.staged else "all" if args.all else "unstaged"
    for line in repos.changes(root, mode):
        print(line)


def cmd_stage(args):
    root = archive.worktree_root()
    paths = [os.path.relpath(Path(p).resolve(), Path(root).resolve()) if os.path.isabs(p) else p for p in args.paths]
    why = gates.unready(root, paths)
    if why:
        raise SystemExit(f"Nothing staged: {why}")
    failures = repos.stage(root, paths)
    if failures:
        raise SystemExit("\n".join(failures))


def cmd_audit_dir(_args):
    root = archive.worktree_root()
    try:
        print(storage.ensure("audit", archive.project_storage(root), root))
    except storage.GitError as error:
        raise SystemExit(f"The audit directory cannot be set up: {error}")


def cmd_audit_publish(args):
    root = archive.worktree_root()
    try:
        committed, pushed = storage.publish("audit", archive.project_storage(root), args.message, root)
        print(("Committed" if committed else "Nothing new to commit") + (", pushed." if pushed else "."))
    except storage.PushError as error:
        print(f"Committed, but not pushed (the next publish sends it): {error}")
    except storage.GitError as error:
        raise SystemExit(str(error))


def cmd_publish(_args):
    """Commit what is new in the stores and, in branch storage, push them: what a SessionEnd archive left unpushed,
    or a publish that failed. A store that does not exist yet is skipped."""
    root = archive.worktree_root()
    mode = archive.project_storage(root)
    for kind in storage.KINDS:
        try:
            if storage.existing(kind, mode, root) is None:
                print(f"{kind}: no store yet.")
                continue
            committed, pushed = storage.publish(kind, mode, f"{kind}: catch up", root)
            done = "committed" if committed else "nothing new to commit"
            print(f"{kind}: {done}" + (", pushed." if pushed else "."))
        except storage.PushError as error:
            print(f"{kind}: not pushed: {error}")
        except storage.GitError as error:
            raise SystemExit(f"{kind}: {error}")


def import_source(source, target, root):
    """What `hone import-storage SOURCE` copies from: a function giving the store of each kind (or None), and how to
    name the source in messages and commits."""
    if source in config.STORAGES:
        if source == target:
            raise SystemExit(f"The project already uses {target} storage: set the new one in .claude/hone.json first.")
        return (lambda kind: storage.existing(kind, source, root)), f"{source} storage"
    folder = Path(source).expanduser().resolve()
    if not any((folder / name / ".git").exists() for name in storage.KINDS.values()):
        raise SystemExit(f"{source} is neither local, branch nor the folder of a local store (~/.hone/<repo>-<hash>).")
    if folder == storage.local_root(root).resolve():
        raise SystemExit(f"{folder} is this project's own store.")

    def store(kind):
        path = folder / storage.KINDS[kind]
        return path if (path / ".git").exists() else None

    return store, f"store {folder.name}"


def cmd_import_storage(args):
    """Copy the runs, retros and audits of another store into the one .claude/hone.json names: the store of the other
    kind of storage, or the folder of a local store, such as the one this project had before it moved."""
    root = archive.worktree_root()
    target = archive.project_storage(root)
    source_store, label = import_source(args.source, target, root)
    for kind in storage.KINDS:
        try:
            source = source_store(kind)
            if source is None:
                print(f"{kind}: no {kind} store in {label}, nothing to import.")
                continue
            dest = storage.ensure(kind, target, root)
            for item in source.iterdir():
                if item.name == ".git":
                    continue
                if item.is_dir():
                    shutil.copytree(item, dest / item.name, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest / item.name)
            committed, pushed = storage.publish(kind, target, f"{kind}: import from {label}", root)
            done = "imported" if committed else "nothing new to import"
            print(f"{kind}: {done}" + (", pushed." if pushed else "."))
        except storage.PushError as error:
            print(f"{kind}: imported and committed, but not pushed (the next publish sends it): {error}")
        except storage.GitError as error:
            raise SystemExit(f"{kind}: {error}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="hone", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("config").set_defaults(func=cmd_config)
    sub.add_parser("issue-url").set_defaults(func=issue.cmd_issue_url)
    sub.add_parser("archive-path").set_defaults(func=lambda _a: print(archive.archive_dir()))
    sub.add_parser("start").set_defaults(func=archive.cmd_start)
    finish = sub.add_parser("finish")
    finish.add_argument("--status", choices=["done", "abandoned"], required=True)
    finish.add_argument("--force", action="store_true", help="archive a plan that is already archived")
    finish.set_defaults(func=archive.cmd_finish)
    sub.add_parser("auto").set_defaults(func=archive.cmd_auto)
    sub.add_parser("pending").set_defaults(func=archive.cmd_pending)
    changes = sub.add_parser("changes")
    which = changes.add_mutually_exclusive_group()
    which.add_argument("--staged", action="store_true", help="the staged files")
    which.add_argument("--all", action="store_true", help="every line of git status --porcelain, in each repository")
    changes.set_defaults(func=cmd_changes)
    stage = sub.add_parser("stage")
    stage.add_argument("paths", nargs="+")
    stage.set_defaults(func=cmd_stage)
    progress_parser = sub.add_parser(
        "progress", epilog=record.USAGE, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    progress_parser.add_argument("entries", nargs="*", metavar="ENTRY")
    progress_parser.set_defaults(func=record.cmd_progress)
    sub.add_parser("check-plan").set_defaults(func=plancheck.cmd_check_plan)
    brief_parser = sub.add_parser("brief")
    brief_parser.add_argument("kind", help=f"{', '.join(brief.KINDS)}, or the status of a gate of the step's package")
    brief_parser.add_argument("step")
    brief_parser.add_argument("--package", help="the step's package, when the plan does not tell it (an extra step)")
    brief_parser.add_argument(
        "--resumed", action="store_true", help="a fix round for a coder that holds its first brief: only what changed"
    )
    brief_parser.set_defaults(func=brief.cmd_brief)
    runs = sub.add_parser("runs")
    runs.add_argument("--branch")
    runs.add_argument(
        "--holding", metavar="FILE", help="only runs on versions of hone whose FILE has the text on stdin"
    )
    runs.set_defaults(func=archive.cmd_runs)
    set_type = sub.add_parser("set-type")
    set_type.add_argument("type", choices=archive.TASK_TYPES)
    set_type.add_argument("runs", nargs="+")
    set_type.set_defaults(func=archive.cmd_set_type)
    summary_parser = sub.add_parser("summary")
    summary_parser.add_argument("runs", nargs="*")
    summary_parser.set_defaults(func=summary.cmd_summary)
    show = sub.add_parser("show")
    show.add_argument("run")
    show.add_argument("file")
    show.set_defaults(func=archive.cmd_show)
    evidence_parser = sub.add_parser("evidence")
    evidence_parser.add_argument("run")
    evidence_parser.set_defaults(func=evidence.cmd_evidence)
    retro_parser = sub.add_parser("retro")
    retro_which = retro_parser.add_mutually_exclusive_group()
    retro_which.add_argument("date", nargs="?")
    retro_which.add_argument("--history", action="store_true", help="every proposal of every retro, in short")
    retro_parser.set_defaults(func=retro.cmd_retro)
    retro_page = sub.add_parser("retro-page")
    retro_page.add_argument("date", nargs="?")
    retro_page.add_argument("--out")
    retro_page.set_defaults(func=retro.cmd_retro_page)
    save = sub.add_parser("save-retro")
    save.add_argument("file")
    save.add_argument("--date")
    save.set_defaults(func=retro.cmd_save_retro)
    sub.add_parser("audit-dir").set_defaults(func=cmd_audit_dir)
    audit_publish = sub.add_parser("audit-publish")
    audit_publish.add_argument("-m", "--message", required=True)
    audit_publish.set_defaults(func=cmd_audit_publish)
    import_storage = sub.add_parser("import-storage")
    import_storage.add_argument("source", help="local, branch or the folder of a local store")
    import_storage.set_defaults(func=cmd_import_storage)
    sub.add_parser("publish").set_defaults(func=cmd_publish)
    sub.add_parser("doctor").set_defaults(func=doctor.cmd_doctor)
    argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(argv)
    # An error belongs to the repository the command ran in, which is not always the session's project.
    source, project = f"hone {args.command}", os.getcwd()
    try:
        args.func(args)
    except PermissionError as error:
        errlog.record(source, error, project=project)
        raise SystemExit(f"{error}\n\n{sandbox_fix(argv)}")
    except SystemExit as stop:
        if isinstance(stop.code, str) and SANDBOX_DENIAL in stop.code:
            errlog.record(source, stop, project=project)
            raise SystemExit(f"{stop.code}\n\n{sandbox_fix(argv)}")
        raise
    except Exception as error:  # an unexpected failure: shown as before, and recorded for hone doctor
        errlog.record(source, error, project=project)
        raise


if __name__ == "__main__":
    sys.exit(main())
