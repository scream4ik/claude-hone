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
  hone save-retro FILE [--date D]  move a retro report into the archive (replaces the one of DATE)
  hone audit-dir                   print the audit directory, creating it
  hone audit-publish -m MESSAGE    commit everything new in the audit directory (and push it in branch storage)
"""

import argparse
import json
import sys

from hone import archive, config, storage


def cmd_config(_args):
    root = archive.worktree_root()
    try:
        cfg = config.load(root)
    except config.ConfigError as error:
        raise SystemExit(str(error))
    print(json.dumps(cfg, indent=2, ensure_ascii=False))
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
        storage.publish("audit", archive.project_storage(root), args.message, root)
        print("Committed" + (" and pushed." if archive.project_storage(root) == "branch" else "."))
    except storage.PushError as error:
        print(f"Committed, but not pushed (the next publish sends it): {error}")
    except storage.GitError as error:
        raise SystemExit(str(error))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hone", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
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
    save = sub.add_parser("save-retro")
    save.add_argument("file")
    save.add_argument("--date")
    save.set_defaults(func=archive.cmd_save_retro)
    sub.add_parser("audit-dir").set_defaults(func=cmd_audit_dir)
    audit_publish = sub.add_parser("audit-publish")
    audit_publish.add_argument("-m", "--message", required=True)
    audit_publish.set_defaults(func=cmd_audit_publish)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
