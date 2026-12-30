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

Each phase ends with the command for the next one, and once 10 runs wait for a retro, hone reminds you when you
start the next task: first an audit, then the retro. The orchestrator of `/hone:development` only dispatches, so Haiku
saves most of its cost.

Start with a task of two or three steps: on the monorepo hone grew on, the last two of that size took their sub-agents
17 and 33 minutes and about 85k output tokens each. When a feature's details are still open, run
`/hone:requirements <task>` first, then `/hone:architect` without a task. If something goes wrong, `/hone:doctor` says
what and how to fix it.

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
down, the more the reviewers have to check against. hone's own reviewer works for any language and names no framework:
rules such as "no `useMemo` without a measured need" belong in your skill. No skill yet? `/hone:init` drafts one from
your code and a few questions.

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

hone grew out of a pipeline used daily on a private monorepo. In its first five weeks there it archived 98 runs, and 9
retros reviewed 96 of them. Not every number went the right way, and not every better number is a better result:

| Feature runs, by retro | Dec 2 | Dec 7 | Dec 14 | Dec 25 | Dec 29 |
|---|---|---|---|---|---|
| Runs / steps | 3 / 39 | 7 / 83 | 9 / 74 | 8 / 141 | 11 / 120 |
| Plan amendments per step | 0.33 | 0.13 | 0.27 | 0.28 | 0.15 |
| Blocking findings per review | 0.39 | 0.40 | 0.26 | 0.54 | 0.26 |
| Fix rounds per step | 0.31 | 0.43 | 0.28 | 0.53 | 0.24 |
| Output tokens per step | 84k | 62k | 57k | 83k | 80k |

- **It checks its own fixes.** The last four retros reached a verdict on 27 earlier prompt changes: 16 worked, 3 helped
  in part, 8 did not, and each of the 8 got a follow-up proposal. One of the first told coders to run slow test suites
  in the foreground and made them send duplicate reports instead: from 1 to 13 in the next period. The next retro
  replaced it; duplicates fell to 2.
- **It finds out why a number got worse.** Blocking findings per review doubled in the period before Dec 25. More than
  half of them said that a rule has no test that would fail without it, mostly in code that was right. Two changes
  followed. Since 0.33.0 the coder gets the reviewer's list of wrong code to try, and that did little: features went
  from 0.54 to 0.50, and on a second project about half of the first reviews still blocked. Since 0.38.0 a small test
  gap no longer blocks a step; it is fixed in the package's last step.
- **So most of the last drop is a new rule, not better code.** The 8 feature runs since 0.38.0 drew 0.04 blocking
  findings per review, and cleanup items rose from 0.22 to 1.01 per review. What it saves is fix rounds.
- **A change that worked, on a second project.** Another private codebase has 46 runs and 4 retros. There, 37% of the
  repeated reviews of a step blocked it again (21 of 57). Since 0.29.0 changed what a repeated review may block on, 9%
  do (16 of 180, on the same models).
- **What it has not fixed yet.** Plans still state things about existing code or a library that are not so: in 6 of the
  23 runs of the last retro this cost an amendment. Features need half the amendments of the period before, but no fewer
  than on Dec 7.
- **It does not make runs cheaper by itself.** A feature step fell from 84k output tokens to 57k, then rose to 83k, and
  with half the fix rounds it still takes 80k.
- **What it does not prove yet.** The data comes from two codebases, the table from one. Defect rates move with the kind
  of task: in the last period a feature drew 0.26 blocking findings per review, a change to existing behaviour 0.31.
  They move with the models too, and those changed in the middle of the Dec 25 period. That is why hone compares runs
  only within a task type and records the model of every agent.

The start of a real retro, anonymized; the [whole report](docs/example-retro.md) has every metric and proposal:

[![A retro page: metrics by task type against the previous retro, what moved, and the first proposal with its evidence](docs/images/retro-example.png)](docs/example-retro.md)

## Cost

hone spends tokens on purpose: every step gets its own coder and an independent reviewer. On the monorepo above a
feature step takes about 80k output tokens and 8M input tokens, on the second project 84k and 6M; more than 90% of the
input is cache reads. Start `/hone:development` in a session on Haiku (`claude --model haiku "/hone:development"`): its
orchestrator only dispatches and keeps records, and that saves most of its cost.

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

A package can also have checks of your own after the review of each step, such as a QA agent that tries the feature:
`"gates": [{"status": "qa", "agent": "web-qa"}]`. The step then shows `qa` while your agent works, and is not done
before it approves. See [docs/custom-agents.md](docs/custom-agents.md#4-a-gate-a-check-of-your-own).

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

## Your way to be asked

`/hone:development` asks for your decisions in Claude Code's question dialog. To be asked in another way, such as a
notification on your phone, describe it in your `~/.claude/CLAUDE.md` or the project's, and name the dialog's tool:

```md
## Questions
Send me every decision with `notify-me "<question>"`, not with AskUserQuestion.
```

The orchestrator reads that at the start and can forget it hours later. So when it opens the dialog all the same, a hook
holds the dialog once and shows it the section that names `AskUserQuestion`. In the terminal you then see a hook error
that says "Nothing is broken": Claude Code labels every held call that way. You see the same when hone does not launch
an agent a second time, a step that waits for your answer, or an extra step whose text the orchestrator left out.

## Audits

`/hone:audit` reviews a package's code against its skill's rules, noting for each problem whether a person or an agent
wrote it. It changes no code: `/hone:requirements` turns its findings into one task, with the prompt the audit ends
with, and the next retro takes up its rule questions ([after an audit](docs/pipeline.md#after-an-audit)).

## What hone runs on your machine

- **Eight hooks**, Python 3 with the standard library only, that do nothing outside a hone run. They block paths into
  the run archive, log each sub-agent's report with its tokens, time and tool calls, record what each session cost,
  set a step's status when its sub-agent is launched and refuse a launch sent twice, check the tables of
  `plans/progress.md` after an edit by hand, show the orchestrator your own rule on the question dialog before it opens
  one ([your way to be asked](#your-way-to-be-asked)), remind an architect, a retro or an audit whose context was compacted to
  read again what it wrote down, remind you of a retro when one is due, and archive a finished run when the session
  ends. They read only the transcripts and those instructions on your disk, mask values that look like
  secrets, and never stop your work: errors go to `~/.hone/errors.log`.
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

`python3 tests/run.py` runs the tests; CI runs them on Linux and Windows. `evals/run.sh` runs the
evals of the prompts, which call the model: see [evals/README.md](evals/README.md). A `/hone:retro` run against a
checkout loaded this way applies its proposals to the plugin's own files; against an installed copy, it writes them
up for this repository. [CONTRIBUTING.md](CONTRIBUTING.md) says how to report a bug and send a change.

## License

[Apache License 2.0](LICENSE).
