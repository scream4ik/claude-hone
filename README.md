# hone

A Claude Code plugin: a planned, reviewed multi-agent development pipeline that records every run and turns the
defects it finds into evidenced fixes to its own prompts.

- `/hone:requirements` turns a request into `plans/requirements.md`.
- `/hone:architect` turns the requirements (or a task, on the Fast Track) into an approved `plans/implementation-plan.md`.
- `/hone:development` executes the plan step by step: a coder per step, a reviewer per step, and an arbiter that amends
  the plan when it is wrong. Every sub-agent report is logged with its cost, and the run is archived when it ends.
- `/hone:retro` reads the archived runs and the latest audit, finds recurring defects of the pipeline, and proposes
  small, evidenced changes to the prompt files, removals included. It applies only what you approve.
- `/hone:audit` reviews the code against the project's own rules and writes a refactoring backlog.
- `/hone:init` sets hone up in a project.

The rules of the pipeline are in [docs/pipeline.md](docs/pipeline.md).

## Requirements

Claude Code, git and Python 3 (standard library only). `gh` if you want `/hone:development` to open pull requests.

## Install

This repository is its own plugin marketplace. In Claude Code:

```
/plugin marketplace add scream4ik/claude-hone
/plugin install hone@hone
```

To turn it on for everyone who works on a project, install it with project scope from the shell; the entry goes in
the project's `.claude/settings.json`, which you commit:

```sh
claude plugin install hone@hone --scope project
```

To work on the plugin itself, clone it and load the checkout for one session:

```sh
git clone https://github.com/scream4ik/claude-hone.git
claude --plugin-dir ./claude-hone
```

## Set up a project

Run `/hone:init` in the project. It proposes `.claude/hone.json`: the project's packages, the skill that holds each
package's rules, the agents for its steps and its check commands. It writes the file once you confirm, and shows the
settings you may want to add:

```json
{
  "permissions": { "allow": ["Bash(hone:*)"] },
  "sandbox": { "excludedCommands": ["hone:*"] }
}
```

The first line lets the skills run `hone` without asking each time. The second matters only if you use Claude Code's
sandbox: `hone` writes outside the project and, with `branch` storage, commits through the repository's
`.git/worktrees` and pushes to origin, which the sandbox blocks even with `allowWrite`. Write the pattern exactly as
shown: `hone` and `hone *` do not match.

`hone config` prints the configuration with every default filled in.

## Storage: where runs and audits are kept

Every finished `/hone:development` run is archived: its plan, progress and sub-agent reports, each with its cost.
`/hone:retro` adds its reports there, and `/hone:audit` keeps its reports in a second store. Both live outside the code
checkout and are shared by every worktree of the repository. `storage` in `.claude/hone.json` chooses where:

| | `local` (default) | `branch` |
|---|---|---|
| Where | `~/.hone/<repo>-<hash>/hone-archive` and `.../hone-audit`, git repositories without a remote | orphan branches `hone-archive` and `hone-audit` of the project's repository, checked out at `~/<repo>-hone-archive` and `~/<repo>-hone-audit` |
| Leaves the machine | never | pushed to origin |
| Other machines and teammates | do not see it | share it |
| Backup | none: it goes with the disk | origin |
| Who can read it | you | everyone who can read origin: plans, agent reports, pieces of code |

Use `branch` only where everyone who can read origin may read those. With `branch`, `hone` pushes each time it writes
the store: when `/hone:development` archives a run, when `/hone:retro` saves its report, when `/hone:audit` publishes
one. A finished run that `/hone:development` did not archive is archived when the session ends; that one is committed
but pushed only with the next write, because Claude Code gives a plugin's end-of-session hooks about 1.5 s.

The setting is part of `.claude/hone.json`, so commit it: a clone with another setting keeps a store of its own. To
change it later, change `storage`, then copy what the old store holds into the new one (in Claude Code, where `hone` is
on the PATH):

```sh
hone import-storage local    # or: hone import-storage branch
```

A hook keeps every agent out of the archive; only the `hone` command reaches it.

## The `hone` command

The plugin puts `hone` on the PATH of Claude Code's Bash tool. `hone --help` lists its commands: `config`,
`archive-path`, `finish`, `auto`, `pending`, `runs`, `set-type`, `summary`, `show`, `retro`, `save-retro`,
`audit-dir`, `audit-publish`, `import-storage`.

## License

[Apache License 2.0](LICENSE).
