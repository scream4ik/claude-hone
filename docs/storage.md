# Storage: where runs and audits are kept

Every finished `/hone:development` run is archived: its plan, progress and sub-agent reports, each with its cost, and
what each session of the run cost.
`/hone:retro` adds its reports there, and `/hone:audit` keeps its reports in a second store. Both live outside the code
checkout and are shared by every worktree of the repository. `storage` in `.claude/hone.json` chooses where:

| | `local` (default) | `branch` |
|---|---|---|
| Where | `~/.hone/<repo>-<hash>/hone-archive` and `.../hone-audit`, git repositories without a remote | orphan branches `hone-archive` and `hone-audit` of the project's repository, checked out at `~/<repo>-hone-archive` and `~/<repo>-hone-audit` (`~/<repo>-<hash>-hone-archive` and so on when another repository of that name has those) |
| Leaves the machine | never | pushed to origin |
| Other machines and teammates | do not see it | share it |
| Backup | none: it goes with the disk | origin |
| Who can read it | you | everyone who can read origin: plans, agent reports, pieces of code |

Use `branch` only where everyone who can read origin may read those.

## When `branch` storage pushes

`hone` pushes each time it writes the store: when `/hone:development` archives a run, when `/hone:retro` saves its
report, when `/hone:audit` publishes one. A finished run that `/hone:development` did not archive is archived when the
session ends; that one is committed but pushed only with the next write, because Claude Code gives a plugin's
end-of-session hooks about 1.5 s. A push that failed is also sent with the next write. `hone publish` sends both at
once, and `/hone:doctor` shows when there is something to send.

## Changing the storage

The setting is part of `.claude/hone.json`, so commit it: a clone with another setting keeps a store of its own. To
change it later, change `storage`, then copy what the old store holds into the new one. Run it in Claude Code, where
`hone` is on the PATH:

```sh
hone import-storage local    # or: hone import-storage branch
```

## Several projects, and moving one

Every repository has stores of its own, and the worktrees of one repository share them. A local store's folder name
hashes the path of the repository's `.git`, so two projects of the same name keep apart; a branch store's checkout gets
the same hash in its name when a repository of the same name has the plain one already.

Because of that hash, a project that moves or is renamed no longer finds its local store: hone starts an empty one,
and the old one stays where it was. `/hone:doctor` finds it and offers to copy it back:

```sh
hone import-storage ~/.hone/<repo>-<old hash>
```

With `branch` storage, the stores' checkouts lose their link to a repository that moved: run `git worktree repair` in
the project.

## The sandbox

If you use Claude Code's sandbox, add `hone *` to `sandbox.excludedCommands`:

```json
{ "sandbox": { "excludedCommands": ["hone *"] } }
```

`hone` writes its stores outside the project and, with `branch` storage, commits through the repository's
`.git/worktrees` and pushes to origin. The sandbox blocks all of that, and `sandbox.filesystem.allowWrite` does not
reach `.git/worktrees`. The older form `hone:*` matches too; a bare `hone` matches only the command with no
arguments.

The exclusion covers `hone` only as a command of its own: `cd <folder> && hone ...` or `hone ... && ls` still runs
inside the sandbox, and its writes are refused. When that happens, `hone` says so and prints the command to run alone.

## Who reads the archive

A hook keeps every agent out of the archive: old plans and reports describe code as it was, and an agent that read them
would work from stale facts. Only the `hone` command reaches it, and only `/hone:retro` reads past runs.
