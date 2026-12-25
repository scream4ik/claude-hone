# hone

[![tests](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml/badge.svg)](https://github.com/scream4ik/claude-hone/actions/workflows/tests.yml)

**Claude Code agents that stop repeating their mistakes.**

https://github.com/user-attachments/assets/30729a95-c2aa-4ca7-8682-3aab4ce69aef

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

Then in your project, each hone command in a session of its own:

```sh
claude "/hone:init"                                                # once: packages, test commands, settings
claude --model opus "/hone:architect add rate limiting to login"   # writes the plan, you approve it
claude --model haiku "/hone:development"                           # builds it step by step, each step reviewed
claude --model opus "/hone:retro"                                  # every few runs: what to fix in the prompts
```

Each phase ends with the command for the next one. The orchestrator of `/hone:development` only dispatches, so Haiku
saves most of its cost.

Start with a task of two or three steps: on the monorepo hone grew on, such a fix took its sub-agents about 25 minutes
and 60k output tokens. When a feature's details are still open, run `/hone:requirements <task>` first, then
`/hone:architect` without a task. If something goes wrong, `/hone:doctor` says what and how to fix it.

You need Claude Code, git and Python 3.9 or newer, and `gh` if hone should open pull requests. hone is built for
multi-step features and refactorings; for a one-line fix it is more process than you need.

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
amends the plan and the run goes on. When the work needs a step the plan lacks, the arbiter plans it inside the run,
and you accept it with one answer. Only questions about *what* to build come back to you.

**Your rules, not ours.** Each package's skill, or your `CLAUDE.md`, says where its logic lives. The architect plans by
it, the reviewers check against it, and `/hone:audit` finds what slipped through. The more of your rules are written
down, the more the reviewers have to check against.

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
- **`/hone:retro`** proposes the prompt changes, as above.

The full rules are in [docs/pipeline.md](docs/pipeline.md).

## Does it work?

hone grew out of a pipeline used daily on a private monorepo. Over two weeks it archived 43 runs, and 6 retros
reviewed them:

- **It checks its own fixes.** The latest retro judged 12 earlier prompt changes: 7 worked, 5 did not, and it proposed
  a replacement for each of the 5. One of the first told coders to run slow test suites in the foreground and made
  them send duplicate reports instead: from 1 to 13 in the next period. The next retro replaced it; duplicates fell
  to 2.
- **Plans need fewer repairs.** Plan amendments per feature step fell from 0.33 to 0.13 between the last two retros,
  and no feature run after the first escalated a question to the user.
- **Its numbers cut its cost.** Guided by `hone summary`, the input tokens of a plan step fell from about 19M to about
  6M for a feature step today, the orchestrator's by two thirds.
- **What it has not fixed yet.** After a rule that every test must be able to fail, findings of tests that could never
  fail went from 4 to 0 in the next two periods, then came back in 6 of the next 10 runs: missing tests and tests that
  cannot fail are 34 of the 57 blocking findings in feature runs. hone 0.11.0 replaces the advice with a check, in
  which the coder breaks the code for each case and watches its test fail; the next retro will say whether it worked.
- **Its numbers needed checking too.** A 12.8-hour wait on a permission prompt was counted as agent time, and a run
  whose step ids had a hyphen showed as one step. `hone summary` now counts both right.
- **What it does not prove yet.** The data comes from one codebase, and defect rates move more with the kind of task
  than with the prompt version: over the last 12 runs a feature drew 0.40 blocking findings per review, a refactoring
  0.14. That is why hone compares runs only within a task type.

The start of a real retro, anonymized; the [whole report](docs/example-retro.md) has every metric and proposal:

[![A retro page: metrics by task type against the previous retro, what moved, and the first proposal with its evidence](docs/images/retro-example.png)](docs/example-retro.md)

## Cost

hone spends tokens on purpose: every step gets its own coder and an independent reviewer. On the monorepo above a
feature step takes about 62k output tokens and 6M input tokens, 95% of them cache reads. Start `/hone:development` in
a session on Haiku (`claude --model haiku "/hone:development"`): its orchestrator only dispatches and keeps records,
and that saves most of its cost.

Choose the model when you start the session. `/hone:requirements` and `/hone:architect` ask for Opus, but Claude Code
gives a skill its model only for the turn that starts it: after your first answer the session's model takes over.

## Reference

The rest of this page is for when you need it: configuration, how tasks share a checkout, audits, and what hone runs
on your machine.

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
A change the retro proposes to hone's own files comes with a link to a ready issue in this repository, which you
review and submit if you want; `"plugin_proposals": "off"` in `.claude/hone.json` turns those offers off. At its
finish, `/hone:development` asks which of the problems found outside the task to fix; with `"found_items": "fix"` it
asks nothing: it fixes the defects, leaves the tidying and what only a changed requirement would fix, and says why.
With `"overview": "on"`, `/hone:architect` also writes `plans/overview.md`: the plan in plain English for your team,
to read before the work starts, completed at the finish with what changed against the plan.

Add these to `.claude/settings.json` (shared) or `.claude/settings.local.json` (yours):

```json
{
  "permissions": { "allow": ["Bash(hone *)"] },
  "sandbox": { "excludedCommands": ["hone *"] }
}
```

The first line lets the skills run `hone` without asking. The second matters only with Claude Code's sandbox; the
older form `hone:*` matches too, a bare `hone` does not. It covers `hone` only as a command of its own, not
`cd <folder> && hone ...`. To turn hone on for the whole team, install it with
`claude plugin install hone@hone --scope project` and commit the settings.

## Tasks, worktrees and `plans/`

`plans/` holds the task at hand: its requirements, plan, progress and the reports logged while it runs. It is working
state, so hone keeps it out of git in `.git/info/exclude`; the archive keeps every run once it ends. Give each task a
worktree of its own (`claude --worktree rate-limits`): each has its own `plans/`, so tasks run side by side, while the
archive is shared. In a single checkout tasks run one after another: finish a run with `/hone:development`, or end it
with `hone finish --status abandoned`.

Runs and audits live outside your checkout: by default in `~/.hone` on your machine, or with `branch` storage in
orphan branches pushed to origin, shared with everyone who can read it. See [docs/storage.md](docs/storage.md).

A package can live in a git submodule: hone finds it from the package's `path`, keeps paths relative to the main
repository, reviews the submodule's own changes, and at the finish opens a pull request in the submodule and one in
the main repository, linked to each other. See
[packages in git submodules](docs/pipeline.md#packages-in-git-submodules).

## Audits

`/hone:audit` reviews a package's code against its skill's rules, noting for each problem whether a person or an agent
wrote it. It changes no code: `/hone:requirements` turns its findings into one task, with the prompt the audit ends
with, and the next retro takes up its rule questions ([after an audit](docs/pipeline.md#after-an-audit)).

## What hone runs on your machine

- **Six hooks**, Python 3 with the standard library only, that do nothing outside a hone run. They block paths into
  the run archive, log each sub-agent's report with its tokens, time and tool calls, record what each session cost,
  check the tables of `plans/progress.md` after each edit of it, remind an architect, a retro or an audit whose context
  was compacted to read again what it wrote down, and archive a finished run when the session ends. They read only the
  transcripts on your disk, mask values that look like secrets, and never stop your work: errors go to
  `~/.hone/errors.log`.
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
