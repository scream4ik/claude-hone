# hone

[![tests](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml/badge.svg)](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml)

**Claude Code agents that stop repeating their mistakes.**

hone runs each task through a plan, step-by-step coding and an independent review of every step. It records what went
wrong in every run, and every few runs it proposes evidence-backed fixes to its own prompts. You approve each one.

```
requirements → plan → code ⇄ review → archive → retro → better prompts
```

## Quick start

```
/plugin marketplace add scream4ik/claude-hone
/plugin install hone@hone
```

Then, in your project:

```
/hone:architect add rate limiting to login   # fresh session: writes the plan, you approve it
/hone:development                            # fresh session: builds it step by step, reviewed
/hone:retro                                  # every few runs: what to fix in the prompts
```

Add `plans/` to your `.gitignore`: hone keeps the task at hand there. Nothing else needs setting up: hone treats the
repository as one package. For a monorepo, or to give hone your test and lint commands, run `/hone:init` once. You
need Claude Code, git and Python 3.9 or newer; `gh` if you want pull requests opened for you. Best, give each task a
worktree of its own: see [Tasks, worktrees and `plans/`](#tasks-worktrees-and-plans).

## Why

Coding agents make the same mistakes again and again: a rule in a prompt is skipped, a plan misses a file, a review
lets a test through that can never fail. Adding rules by hand makes prompts longer and each rule weaker, and you never
learn whether a rule helped.

hone treats its prompts like code. Every run is recorded, every defect is traced to the file that should have
prevented it, and a change to a prompt has to earn its place with evidence, then prove it worked.

It is built for multi-step features and refactorings in a codebase whose rules are written down. For a one-line fix it
is more process than you need.

## How it works

```mermaid
%%{init: {"flowchart": {"rankSpacing": 30, "nodeSpacing": 30}}}%%
flowchart TD
    plan["/hone:requirements → /hone:architect"] --> dev
    subgraph dev ["/hone:development, each step"]
        direction LR
        arbiter["arbiter"] -. "amendment" .-> coder["coder"]
        coder -. "plan is wrong" .-> arbiter
        coder --> reviewer["reviewer"]
        reviewer -- "changes requested" --> coder
    end
    dev --> archive[("archive: reports and cost")]
    archive --> retro["/hone:retro: prompt fixes you approve ↺"]
    audit["/hone:audit"] --> retro
```

- **`/hone:requirements`** turns a request into requirements with acceptance criteria, asking only what matters.
- **`/hone:architect`** turns them, or a task on the Fast Track, into a plan of small steps: the files each step may
  change, its tests, the commands that prove it done. You approve the plan.
- **`/hone:development`** runs the plan. Each step gets a coder and then an independent reviewer. When the plan itself
  is wrong, an arbiter amends it instead of stopping the run; only questions about *what* to build come back to you.
  Problems the reviewers come across outside the task are listed at the end, for you to fix now or leave.
- **`/hone:retro`** reads the archived runs, groups their defects by cause and proposes small changes to the prompt
  files, removals included.
- **`/hone:audit`** reviews the code against your project's own rules and writes a refactoring backlog, noting for
  each problem whether a person or an agent wrote it.

The full rules are in [docs/pipeline.md](docs/pipeline.md).

## What makes it different

- **It keeps a record.** Every sub-agent report is archived with its tokens, time and tool calls, and every session of
  a run with what it cost, its sub-agents included. `hone summary` measures fix rounds, review findings, plan
  amendments and cost per run, per phase, per agent and per task type, and from the tool calls the failures, the
  waiting loops, the commands an agent runs again and again and how much each tool and file put into the context,
  without a model.
- **Fixes need evidence.** `/hone:retro` proposes a change only for a defect seen at least twice, or once if it reached
  your main branch. Later retros check whether the change worked, and replace it if it did not.
- **It prunes.** It looks for rules to delete as hard as for rules to add, and counts the words each proposal adds.
- **It can't cheat.** A proposal that would weaken a safeguard, such as loosening a check until it passes or dropping
  a deleted test's assertions, is listed on its own and never mixed into another.
- **Your rules, not ours.** Each package's skill says where its logic lives. The architect plans by it, the reviewers
  check it, and `/hone:audit` finds what slipped through.

## What a retro looks like

The start of a real project's first retro, after six runs, anonymized. The [whole report](docs/example-retro.md) has
every metric and proposal.

[![A retro page: metrics by task type against the previous retro, what moved, and the first proposal with its evidence](docs/images/retro-example.png)](docs/example-retro.md)

Nothing changes until you approve it. If you want the report as a web page like the one above, the retro makes one
with `hone retro-page` from a template in `templates/`, without the model, and offers to publish it as a private Claude
artifact when your session can.

## Does it work?

hone grew out of a pipeline used daily on a private monorepo. Over its first 25 archived runs (8 days, 4 retros,
22 approved prompt changes):

- **It caught its own bad fix.** A rule that told coders to run slow test suites in the foreground made them send
  duplicate reports instead: from 1 to 13 in the next period. The next retro marked it *did not work* and replaced it;
  duplicates fell to 2.
- **Targeted defects went away.** After a rule that every test must be able to fail, reviewers' findings of tests that
  could never fail went from 4 in the two periods before to 0 in the two after.
- **What it does not prove yet.** Overall defect rates moved more with the kind of task than with the prompt version:
  a removal draws about seven times as many blocking review findings per review as a new feature. That is why hone
  compares runs only within a task type, and 25 runs are not enough to claim more.

## Cost

hone spends tokens on purpose: every step gets its own coder and an independent reviewer, and every run is recorded.
A fix round continues the step's coder, which still holds the step in its context, and each review is a new reviewer.
The orchestrator runs on your session's model, and it only dispatches and keeps records: start
`/hone:development` in a session on Haiku (`/model haiku`) to save most of its cost. It keeps its context small: it
reads only the plan's execution graph, and each coder and reviewer runs `hone brief`, which prints the rules of its
task with only the parts of the plan and the requirements its step needs.
On the monorepo above, a plan step used 50–70k output tokens in all; a small feature on a test project (3–4 steps)
used 12–14k. `hone summary` shows tokens and time per run, per step, per agent and per session (requirements,
architect, the orchestrator), with the largest context each reached, so you can see what a change to the prompts
costs.

## Configure a project

Without configuration, the whole repository is one package with the default agents and no checks. `/hone:init` writes
`.claude/hone.json` with your packages, the skill that holds each package's rules, the agents for its steps and its
check commands:

```json
{
  "packages": [
    {"name": "api", "path": "services/api", "skill": "api", "reviewer": "money-reviewer",
     "checks": {"tests": "npm test --workspace api", "lint": "npm run lint --workspace api"}},
    {"name": "web", "path": "apps/web", "skill": "web"}
  ],
  "storage": "local"
}
```

Coders and reviewers default to `hone:coder` and `hone:code-reviewer`. For any package you can use your own agents,
such as a reviewer that knows your domain's rules: see [docs/custom-agents.md](docs/custom-agents.md). `hone config`
prints the configuration with every default filled in.

`.claude/hone/<name>.md` holds your project's additions to hone's skill or agent of that name, such as
`.claude/hone/architect.md`: each one reads its file before it starts. `/hone:retro` writes them when a fix to hone
only adds a rule and your hone is an installed copy, which an update would overwrite. The fix works in your project
at once, an update keeps it, and the same proposal goes to the hone repository. Once a version of hone holds the fix,
the next retro removes the entry.

Add these to `.claude/settings.json` (shared) or `.claude/settings.local.json` (yours):

```json
{
  "permissions": { "allow": ["Bash(hone:*)"] },
  "sandbox": { "excludedCommands": ["hone:*"] }
}
```

The first line lets the skills run `hone` without asking. The second matters only with Claude Code's sandbox; write
it exactly so, since `hone` and `hone *` do not match.

To turn hone on for everyone who works on the project, install it with project scope and commit the settings:

```sh
claude plugin install hone@hone --scope project
```

## Tasks, worktrees and `plans/`

`plans/` holds the task at hand: its requirements, plan and progress, and the reports the hooks log while it runs.
Keep it out of git. It is working state, and the archive keeps every run once it ends; committed, it would conflict
between branches that run in parallel, and every checkout made after a merge would start with an old run.
`/hone:doctor` warns when git does not ignore it.

Give each task a worktree of its own:

```sh
claude --worktree rate-limits                          # a session in a new worktree
git worktree add ../shop-rate-limits -b rate-limits    # or make one yourself, and start claude there
```

Each worktree has its own `plans/`, so several tasks run side by side, and your main checkout stays free while a run
works through its steps: a run takes every change in its checkout for its own. The archive and audits are shared by
all the worktrees of the repository.

In a single checkout, tasks run one after another. `/hone:requirements` and `/hone:architect` begin by clearing the
last run from `plans/` once it is archived, and refuse to start over an unfinished one: finish it with
`/hone:development`, or end it with `hone finish --status abandoned`.

## What hone runs on your machine

- **Four hooks**, Python 3 with the standard library only, in `hooks/`, started through `hooks/python.sh`, which
  finds Python 3 as `python3`, `python` or `py` and runs it in UTF-8 mode. They do nothing outside a hone run:
  - before every tool call, `guard_archive.py` blocks any path into the run archive;
  - when a sub-agent stops, `log_subagent.py` appends its report to the project's `plans/events.jsonl`, with the model,
    token counts, time and a summary of its tool calls read from that sub-agent's transcript on your disk; the
    commands it keeps are cut to 90 characters, with your home folder as `~` and values that look like secrets masked;
  - when the main conversation finishes a turn, `log_session.py` writes what the session has cost so far, and each of
    its sub-agents, to `plans/sessions.json`, read from the transcripts on your disk (once the run is archived, to
    the archived run): tokens, turns and the largest context, nothing of the conversation itself;
  - when a session ends, `bin/hone auto` measures the session once more, now that its transcript is complete, and
    archives a finished `/hone:development` run.

  A hook never stops your work, so it shows no errors: it writes them to `~/.hone/errors.log`, as `hone auto` does.
  The log holds the error, where in hone it happened and the project's path. It stays on your machine and keeps to
  256 KB.
- **The `hone` command**, a shell wrapper in `bin/` around Python 3 in `lib/`: reads `.claude/hone.json` and keeps
  the archive and audits in `~/.hone`, or with `branch` storage in orphan branches of your repository.
- **The skills and agents** run inside Claude Code like any others; coders run the project's own commands, such as
  its tests and linters, as the plan names them.
- **Network:** hone has none of its own. With `branch` storage, `hone` runs `git fetch` and `git push` against your
  repository's `origin`. Nothing is sent anywhere else, and there is no telemetry.

## Storage

Runs and audits live outside your checkout, shared by its worktrees. By default (`local`) they stay in `~/.hone` on
your machine; with `branch` they go to orphan branches pushed to origin, so the team shares them, and so does
everyone who can read origin. See [docs/storage.md](docs/storage.md).

## The `hone` command

The plugin puts `hone` on the PATH of Claude Code's Bash tool. `hone --help` lists its commands: `config`,
`archive-path`, `start`, `finish`, `auto`, `brief`, `check-plan`, `pending`, `runs`, `set-type`, `summary`, `show`,
`retro`, `retro-page`, `save-retro`, `audit-dir`, `audit-publish`, `import-storage`, `publish`, `doctor`.

## When something goes wrong

Run `/hone:doctor`. It checks the configuration, the settings hone depends on, the stores, the latest runs and the
errors the hooks logged, explains each problem and its fix, and runs the fixes that are `hone` commands once you
agree. Settings stay yours to change.

## Working on hone

```sh
git clone https://github.com/scream4ik/claude-hone.git
claude --plugin-dir ./claude-hone
```

`python3 -m unittest discover -s tests` runs the tests of the `hone` command, the hooks and the Python launcher; CI runs
them on Linux and Windows. `evals/run.sh` runs the evals of the prompts: a hone agent or skill on a prepared
repository, graded on what it does; they call the model, see [evals/README.md](evals/README.md).
`claude plugin validate ./claude-hone` checks the manifest. When `/hone:retro` runs against a checkout loaded this
way, it can apply its proposals to the plugin's own files, and tells you to run the evals before committing them;
against an installed copy, it writes them up for this repository instead.

## License

[Apache License 2.0](LICENSE).
