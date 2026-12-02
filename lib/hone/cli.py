"""The `hone` command: the project's configuration, the run archive and the audit store.

  hone config                      the project's .claude/hone.json with every default filled in, and what it needs
  hone archive-path                print the archive directory (for the user; agents use the commands below)
  hone finish --status STATUS      archive the run in plans/ (STATUS: done | abandoned)
  hone auto                        SessionEnd hook: archive the run if every step is done and it is not archived yet;
                                   reads the hook input on stdin, never fails
  hone pending                     list archived runs that no retro covers yet
  hone runs [--branch BRANCH]      list every archived run (or those of BRANCH)
  hone set-type TYPE RUN_ID ...    set the task type of runs whose plan has no Type line
  hone summary [RUN_ID ...]        metrics and cost of the given runs (default: pending) and the size of the prompt
                                   files, as Markdown
  hone show RUN_ID FILE            print one file of an archived run (progress.md, events.jsonl, ...)
  hone retro [DATE]                print the latest retro report, or the one of DATE
  hone retro-page [DATE] [--out F] write the latest retro report (or the one of DATE) as a web page and print its path;
                                   by default in the system's temporary directory, outside the repository
  hone save-retro FILE [--date D]  move a retro report into the archive (replaces the one of DATE)
  hone audit-dir                   print the audit directory, creating it
  hone audit-publish -m MESSAGE    commit everything new in the audit directory (and push it in branch storage)
  hone import-storage SOURCE       after `storage` in .claude/hone.json changed: copy the runs, retros and audits of
                                   the SOURCE store (local | branch) into the store it names now
  hone publish                     commit what is new in the stores and push them (branch storage): what a SessionEnd
                                   archive left unpushed, or a publish that failed
  hone doctor                      check that hone can do its work here, and say how to fix what it cannot

An error the hooks or `hone auto` would keep to themselves goes to ~/.hone/errors.log; `hone doctor` reports it.
"""

import argparse
import json
import shutil
import sys

from hone import archive, config, doctor, errlog, storage

# What a sandbox refusal looks like, and the one setting that lets `hone` through: it writes its stores outside the
# project, commits through the repository's .git/worktrees and pushes, and allowWrite does not reach .git/worktrees.
SANDBOX_DENIAL = "Operation not permitted"
SANDBOX_FIX = (
    "Claude Code's sandbox blocked hone. Let hone run outside it: add \"hone:*\" to sandbox.excludedCommands in\n"
    ".claude/settings.json or .claude/settings.local.json, exactly so (\"hone\" and \"hone *\" do not match):\n"
    '\n  { "sandbox": { "excludedCommands": ["hone:*"] } }\n\n'
    "Then run the command again. Nothing is lost: whatever hone wrote before the refusal is committed\n"
    "the next time it writes the store."
)


def cmd_config(_args):
    root = archive.worktree_root()
    try:
        cfg = config.load(root)
    except config.ConfigError as error:
        raise SystemExit(str(error))
    print(json.dumps(cfg, indent=2, ensure_ascii=False))
    if not config.config_path(root).exists():
        print(
            "\nNo .claude/hone.json: these are the defaults, the whole repository as one package with no skill and no"
            "\nchecks. /hone:init writes a configuration with the project's packages, their skills and check commands."
        )
    missing = [name for name, present in config.project_agents(root).items() if not present]
    if missing:
        print(f"\nNamed in the configuration but missing from the project's .claude/: {', '.join(missing)}")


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


def cmd_import_storage(args):
    """Copy the runs, retros and audits of the other kind of store into the one .claude/hone.json names."""
    root = archive.worktree_root()
    target = archive.project_storage(root)
    if args.source == target:
        raise SystemExit(f"The project already uses {target} storage: set the new one in .claude/hone.json first.")
    for kind in storage.KINDS:
        try:
            source = storage.existing(kind, args.source, root)
            if source is None:
                print(f"{kind}: no {args.source} store, nothing to import.")
                continue
            dest = storage.ensure(kind, target, root)
            for item in source.iterdir():
                if item.name == ".git":
                    continue
                if item.is_dir():
                    shutil.copytree(item, dest / item.name, dirs_exist_ok=True)
                else:
                    shutil.copy2(item, dest / item.name)
            committed, pushed = storage.publish(kind, target, f"{kind}: import from {args.source} storage", root)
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
    sub.add_parser("archive-path").set_defaults(func=lambda _a: print(archive.archive_dir()))
    finish = sub.add_parser("finish")
    finish.add_argument("--status", choices=["done", "abandoned"], required=True)
    finish.add_argument("--force", action="store_true", help="archive a plan that is already archived")
    finish.set_defaults(func=archive.cmd_finish)
    sub.add_parser("auto").set_defaults(func=archive.cmd_auto)
    sub.add_parser("pending").set_defaults(func=archive.cmd_pending)
    runs = sub.add_parser("runs")
    runs.add_argument("--branch")
    runs.set_defaults(func=archive.cmd_runs)
    set_type = sub.add_parser("set-type")
    set_type.add_argument("type", choices=archive.TASK_TYPES)
    set_type.add_argument("runs", nargs="+")
    set_type.set_defaults(func=archive.cmd_set_type)
    summary = sub.add_parser("summary")
    summary.add_argument("runs", nargs="*")
    summary.set_defaults(func=archive.cmd_summary)
    show = sub.add_parser("show")
    show.add_argument("run")
    show.add_argument("file")
    show.set_defaults(func=archive.cmd_show)
    retro = sub.add_parser("retro")
    retro.add_argument("date", nargs="?")
    retro.set_defaults(func=archive.cmd_retro)
    retro_page = sub.add_parser("retro-page")
    retro_page.add_argument("date", nargs="?")
    retro_page.add_argument("--out")
    retro_page.set_defaults(func=archive.cmd_retro_page)
    save = sub.add_parser("save-retro")
    save.add_argument("file")
    save.add_argument("--date")
    save.set_defaults(func=archive.cmd_save_retro)
    sub.add_parser("audit-dir").set_defaults(func=cmd_audit_dir)
    audit_publish = sub.add_parser("audit-publish")
    audit_publish.add_argument("-m", "--message", required=True)
    audit_publish.set_defaults(func=cmd_audit_publish)
    import_storage = sub.add_parser("import-storage")
    import_storage.add_argument("source", choices=config.STORAGES)
    import_storage.set_defaults(func=cmd_import_storage)
    sub.add_parser("publish").set_defaults(func=cmd_publish)
    sub.add_parser("doctor").set_defaults(func=doctor.cmd_doctor)
    args = parser.parse_args(argv)
    source = f"hone {args.command}"
    try:
        args.func(args)
    except PermissionError as error:
        errlog.record(source, error)
        raise SystemExit(f"{error}\n\n{SANDBOX_FIX}")
    except SystemExit as stop:
        if isinstance(stop.code, str) and SANDBOX_DENIAL in stop.code:
            errlog.record(source, stop)
            raise SystemExit(f"{stop.code}\n\n{SANDBOX_FIX}")
        raise
    except Exception as error:  # an unexpected failure: shown as before, and recorded for hone doctor
        errlog.record(source, error)
        raise


if __name__ == "__main__":
    sys.exit(main())
