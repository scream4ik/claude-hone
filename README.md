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
  "permissions": { "allow": ["Bash(hone *)"] },
  "sandbox": { "filesystem": { "allowWrite": ["~/.hone"] } }
}
```

`hone config` prints the configuration with every default filled in.

## Where runs and audits are kept

Outside the code checkout, shared by every worktree of the repository, set by `storage` in `.claude/hone.json`:

- `local` (default): `~/.hone/<repo>-<hash>/hone-archive` and `.../hone-audit`, git repositories without a remote.
  Nothing leaves the machine.
- `branch`: orphan branches `hone-archive` and `hone-audit` of the project's repository, checked out at
  `~/<repo>-hone-archive` and `~/<repo>-hone-audit` and pushed to origin. The archive holds plans and agent reports:
  use it only where everyone who can read origin may read those.

A hook keeps every agent out of the archive; only the `hone` command reaches it. A finished run that
`/hone:development` did not archive is archived when the session ends (committed, not pushed: Claude Code gives a
plugin's end-of-session hooks about 1.5 s).

## The `hone` command

The plugin puts `hone` on the PATH of Claude Code's Bash tool. `hone --help` lists its commands: `config`,
`archive-path`, `finish`, `auto`, `pending`, `runs`, `set-type`, `summary`, `show`, `retro`, `save-retro`,
`audit-dir`, `audit-publish`.

## License

[Apache License 2.0](LICENSE).
