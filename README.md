# hone

[![tests](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml/badge.svg)](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml)

**Claude Code agents that stop repeating their mistakes.**

Plenty of plugins give Claude Code a planner, a coder and a reviewer. hone has them too, but that is not the point.
The point is what happens after a run: hone records every run, traces each defect to the prompt that should have
prevented it, and every few runs proposes fixes to its own prompts, each backed by evidence and checked later to see
whether it worked. You approve every change.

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

Add `plans/` to your `.gitignore`. You need Claude Code, git and Python 3.9 or newer, and `gh` if you want pull
requests opened for you. Without setup, hone treats the repository as one package; for a monorepo, or to give hone
your test and lint commands, run `/hone:init` once.

hone is built for multi-step features and refactorings in a codebase whose rules are written down. For a one-line fix
it is more process than you need.

## What makes it different

**Prompts that improve from evidence, not from guesses.** Adding rules by hand makes prompts longer and each rule
weaker, and you never learn whether a rule helped. `/hone:retro` reads the archived runs, groups their defects by
cause and proposes small changes to the prompt files:

- a change needs a defect seen at least twice, or once if it reached your main branch;
- a later retro checks whether the change worked, and replaces it if it did not;
- it looks for rules to delete as hard as for rules to add, and counts the words each proposal adds;
- a proposal that would weaken a safeguard, such as loosening a check until it passes, is listed on its own and never
  mixed into another.

**Every run is measured, without a model.** Each sub-agent report is archived with its tokens, time and tool calls,
and each session with what it cost. `hone summary` compares fix rounds, blocking review findings, plan defects and
cost per run, per agent, per phase and per task type, and shows the tool calls that waste context: failures, waiting
loops, commands run again and again, files read over and over. A change to a prompt shows up in the numbers.

**A wrong plan does not stop the run.** When a coder finds that the plan contradicts the code or itself, an arbiter
amends the plan and the run goes on. Only questions about *what* to build come back to you.

**Your rules, not ours.** Each package's skill says where its logic lives. The architect plans by it, the reviewers
check against it, and `/hone:audit` finds what slipped through, noting for each problem whether a person or an agent
wrote it.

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
- **`/hone:architect`** turns them into a plan of small steps: the files each step may change, its tests, the
  commands that prove it done. You approve the plan.
- **`/hone:development`** gives each step a coder and then an independent reviewer. Problems the reviewers come across
  outside the task are listed at the end, for you to fix now or leave.
- **`/hone:retro`** and **`/hone:audit`**: see above. An audit changes no code: `/hone:requirements` turns its findings into
  one task, with the prompt the audit ends with, and the next retro takes up its rule questions
  ([after an audit](docs/pipeline.md#after-an-audit)).

The full rules are in [docs/pipeline.md](docs/pipeline.md).

## Does it work?

hone grew out of a pipeline used daily on a private monorepo. Over its first 25 archived runs (8 days, 4 retros,
22 approved prompt changes):

- **It caught its own bad fix.** A rule that told coders to run slow test suites in the foreground made them send
  duplicate reports instead: from 1 to 13 in the next period. The next retro marked it *did not work* and replaced it;
  duplicates fell to 2.
- **Targeted defects went away.** After a rule that every test must be able to fail, reviewers' findings of tests that
  could never fail went from 4 in the two periods before to 0 in the two after.
- **Its numbers halved its cost.** Guided by `hone summary`, the input tokens of a plan step fell from about 19M to
  under 10M, the orchestrator's by two thirds, with fix rounds and blocking findings unchanged.
- **What it does not prove yet.** Overall defect rates moved more with the kind of task than with the prompt version:
  a removal draws about seven times as many blocking findings per review as a new feature. That is why hone compares
  runs only within a task type.

The start of a real retro, anonymized; the [whole report](docs/example-retro.md) has every metric and proposal:

[![A retro page: metrics by task type against the previous retro, what moved, and the first proposal with its evidence](docs/images/retro-example.png)](docs/example-retro.md)

## Cost

hone spends tokens on purpose: every step gets its own coder and an independent reviewer. On the monorepo above a plan
step takes about 80k output tokens and under 10M input tokens, nearly all of them cache reads. Start
`/hone:development` in a session on Haiku (`/model haiku`): its orchestrator only dispatches and keeps records, and
that saves most of its cost.

## Configure a project

`/hone:init` writes `.claude/hone.json` with your packages, the skill that holds each package's rules, the agents for
its steps and its check commands:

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

Coders and reviewers default to `hone:coder` and `hone:code-reviewer`; any package can use your own, such as a
reviewer that knows your domain: see [docs/custom-agents.md](docs/custom-agents.md). `hone config` prints the
configuration with every default filled in. `.claude/hone/<name>.md` holds your project's additions to the hone skill
or agent of that name; `/hone:retro` writes them when your hone is an installed copy, which an update would overwrite.

Add these to `.claude/settings.json` (shared) or `.claude/settings.local.json` (yours):

```json
{
  "permissions": { "allow": ["Bash(hone:*)"] },
  "sandbox": { "excludedCommands": ["hone:*"] }
}
```

The first line lets the skills run `hone` without asking. The second matters only with Claude Code's sandbox; write
it exactly so, since `hone` and `hone *` do not match. It covers `hone` only as a command of its own, not
`cd <folder> && hone ...`. To turn hone on for the whole team, install it with
`claude plugin install hone@hone --scope project` and commit the settings.

## Tasks, worktrees and `plans/`

`plans/` holds the task at hand: its requirements, plan, progress and the reports logged while it runs. It is working
state, so keep it out of git; the archive keeps every run once it ends. Give each task a worktree of its own
(`claude --worktree rate-limits`): each has its own `plans/`, so tasks run side by side, while the archive is shared.
In a single checkout tasks run one after another: finish a run with `/hone:development`, or end it with
`hone finish --status abandoned`.

Runs and audits live outside your checkout: by default in `~/.hone` on your machine, or with `branch` storage in
orphan branches pushed to origin, shared with everyone who can read it. See [docs/storage.md](docs/storage.md).

## What hone runs on your machine

- **Five hooks**, Python 3 with the standard library only, that do nothing outside a hone run. They block paths into
  the run archive, log each sub-agent's report with its tokens, time and tool calls, record what each session cost,
  remind an architect whose context was compacted to read its notes again, and archive a finished run when the
  session ends. They read only the transcripts on your disk, mask values that look
  like secrets, and never stop your work: errors go to `~/.hone/errors.log`.
- **The `hone` command** (`hone --help`), Python 3 in `lib/`: the configuration, briefs, checks, the archive and its
  summaries.
- **No network of its own** and no telemetry. With `branch` storage, `hone` runs `git fetch` and `git push` against
  your repository's `origin`.

When something goes wrong, run `/hone:doctor`: it checks the configuration, settings, stores, latest runs and logged
errors, explains each problem and runs the `hone` fixes you agree to.

## Working on hone

```sh
git clone https://github.com/scream4ik/claude-hone.git
claude --plugin-dir ./claude-hone
```

`python3 -m unittest discover -s tests` runs the tests; CI runs them on Linux and Windows. `evals/run.sh` runs the
evals of the prompts, which call the model: see [evals/README.md](evals/README.md). A `/hone:retro` run against a
checkout loaded this way applies its proposals to the plugin's own files; against an installed copy, it writes them
up for this repository. [CONTRIBUTING.md](CONTRIBUTING.md) says how to report a bug and send a change.

## License

[Apache License 2.0](LICENSE).
