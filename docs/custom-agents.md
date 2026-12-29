# Your own agents in the pipeline

`/hone:development` runs a coder and then a reviewer for every step of the plan. By default they are `hone:coder` and
`hone:code-reviewer`. For any package you can use your own instead: a reviewer that knows your domain's rules, a coder
that knows your framework. You can also add a check of your own after the review, such as a QA agent that tries the
feature: a [gate](#4-a-gate-a-check-of-your-own). Nothing in the plugin changes; you write the agent and name it in
`.claude/hone.json`.

## 1. Write the agent

Put it in your project as `.claude/agents/<name>.md`, like any Claude Code agent. Keep its description narrow, so that
your main session does not hand it ordinary work, and say in its body that the orchestrator's message defines the task
and the reply format.

A reviewer:

```markdown
---
name: money-reviewer
description: "Reviews steps of the api package for money correctness first, then as a general reviewer. Only /hone:development launches it."
tools: Read, Bash
model: sonnet
---

You review one step of an approved hone plan in the api package. The orchestrator's message is your task: it names
the step, what to check it against, and the reply format. Follow that format exactly.

Check money correctness first: every amount is an integer number of cents, each rounding is the one the plan
states, and a test pins it, including the half-cent case. A wrong rounding is BLOCKING, however small.

Then review the step as the message asks. You edit nothing and run no tests, type checks, linters or builds.
```

A coder:

```markdown
---
name: api-coder
description: "Implements one step of an approved hone plan in the api package. Only /hone:development launches it."
model: sonnet
---

You implement one step of an approved hone plan in the api package. The orchestrator's message is your task: it
names the files you may change, what to do when the plan stands in your way, and the reply format. Follow it exactly.

Before you edit, load the api skill and follow it, its Placement rules first. <your framework's conventions>

Change only the files the message allows; a change needed anywhere else is a PLAN_DEFECT, not an edit. Never report
a failing check as passing, never work around the plan, and launch no sub-agents.
```

## 2. Name it for a package

In `.claude/hone.json`, a project agent goes by its bare name; the plugin's agents carry the `hone:` prefix:

```json
{
  "packages": [
    {"name": "api", "path": "packages/api", "skill": "api", "coder": "api-coder", "reviewer": "money-reviewer"},
    {"name": "web", "path": "packages/web", "skill": "web"}
  ]
}
```

`hone config` prints the result and names any agent the configuration mentions that `.claude/agents/` does not hold.
`/hone:architect` writes the agents into the plan's execution graph, so a step of the api package shows
`` `api-coder` / api; review: `money-reviewer` ``, and `/hone:development` launches exactly those. A fix round goes to
the same agent as the step it fixes.

## 3. The contract

The orchestrator sends each agent its task and its reply format in the message. Your agent has to answer in that
format: the orchestrator acts on it, and hone's hook logs every reply, with its cost, for `hone summary` and
`/hone:retro`.

**A coder** replies with these fields, first line first:

| Field | What it holds |
|---|---|
| `STATUS:` | `DONE`, `PLAN_DEFECT` or `BLOCKED` |
| `FILES CHANGED:` | the paths it changed |
| `EXTRA FILES:`, `COLLATERAL:` | changes beyond the step's own files, each with its reason |
| `CLEANUP:` | each cleanup item it was given: fixed, or why not |
| `DONE WHEN:` | each command of the step's Done when: `pass` or `fail`, from one whole run after its last edit |
| `TESTS:` | which test covers each case the step names, and each existing assertion it changed or deleted |
| `DEVIATIONS:` | anything done differently from the plan |
| `PLAN_DEFECT:`, `BLOCKER:` | only with that status: the plan text in conflict and the evidence, or what failed |

It changes only the files the message allows. When the plan stands in its way, it replies `PLAN_DEFECT` instead of
working around it, and `hone:plan-arbiter` amends the plan.

**A reviewer** replies with:

| Field | What it holds |
|---|---|
| `VERDICT:` | `APPROVED`, `CHANGES_REQUESTED` or `PLAN_PROBLEM` |
| `BLOCKING:` | numbered: anything wrong in the step's behaviour, data, tests or scope, however rare the case; or `none` |
| `CLEANUP:` | numbered: text that is now wrong but changes no behaviour, or, begun with `Tests:`, a LOW gap in the tests of correct code; or `none` |
| `FOUND:` | numbered: something wrong outside the step, which the run deals with at its end; each begins with "Defect:" (something goes wrong) or "Tidy:" (nothing does); or `none` |
| `NON_BLOCKING:` | numbered suggestions where nothing is wrong; or `none` |
| `PLAN_PROBLEM:` | only when the plan or the requirements themselves are wrong, or the plan's text forces a defect |
| `CHECKED:` | what it verified, which nobody acts on |

It edits nothing and runs no tests, type checks, linters or builds: the coder's Done when and the plan's verification
steps run them.

Your agent does not need a copy of these fields, or of the rules behind them: the message carries both. A copy goes
stale when hone changes them, and then your agent reads two texts that disagree. If you keep one, `/hone:doctor`
warns when it lacks a field of the installed hone.

The project's additions to the coder's and the reviewer's instructions, `.claude/hone/coder.md` and
`.claude/hone/code-reviewer.md`, which `/hone:retro` writes, reach your agent in the message as well. Your agent need
not read those files.

## 4. A gate: a check of your own

A gate is one more agent that has to approve each step of a package: a QA agent that starts the application and tries
the feature, a security or accessibility check, a check of a migration. It runs after the review approves the step and
before the step is staged, and the step's status in `plans/progress.md` is the gate's while it works.

```json
{
  "packages": [
    {"name": "web", "path": "packages/web", "gates": [{"status": "qa", "agent": "web-qa"}]}
  ]
}
```

`status` is one word in small letters; hone's own words (`review`, `done`, …) are taken. Several gates run one after
another, in the order of the list. The agent is a file of yours, like the ones above:

```markdown
---
name: web-qa
description: "QA gate of the web package: tries a finished step in the running application. Only /hone:development launches it."
tools: Read, Bash
model: sonnet
---

You try one finished step of the web package in the running application. The orchestrator's message is your task: it
names the step, what it has to do, and the reply format. Follow that format exactly.

Start the application with `npm run dev -w web` in the background and wait for http://localhost:5173. Try the step as a
user would: its main case, each error its text names, and what happens with an empty and a very long input. Stop the
application before you reply.
```

For a short check you need no agent file: name Claude Code's own `general-purpose` as the agent and write what the gate
checks into the project's CLAUDE.md, under a heading with the gate's status. The brief sends the agent there.

What happens then:

- **The gate gets its brief from `hone brief qa <step>`:** the step, its requirements and contract, the files, what the
  coder reported, and at a second check its own last report with the changes since.
- **It answers in the reviewer's format,** and its verdict does what a review's does. `CHANGES_REQUESTED` is a fix
  round: the coder gets the gate's `BLOCKING` list, a new review follows, and then the gates again. These rounds count
  toward the same limit of 2 per step. `PLAN_PROBLEM` goes to the plan arbiter. An agent that cannot do its check, for
  a reason outside the step, replies `BLOCKED:`, and the run asks you.
- **hone holds the order.** It refuses to stage a step or to mark it `done` before its gates have approved it. You can
  let one step through: tell the orchestrator to go on without the gate, and it records your words.
- **A step that writes no files,** such as the plan's verification step, skips the gates.
- The gate's reports and their cost are in the log, and `hone summary` has a table of what each gate found.

A gate costs an agent per step, and starting an application takes time. A check that a command can do belongs in the
package's `checks`, which the plan runs anyway. One that makes sense only once, on the whole feature, belongs in the
plan's last step: say so in the package's skill.

## 5. What you get

- `hone summary` groups steps by their coder, so your coder gets its own row in "By agent": fix rounds, review
  findings, plan defects and time per step. A reviewer's findings count in the row of the coder whose steps it
  reviewed.
- `/hone:retro` traces defects to the file that should have prevented them, your agent's included. Your agent is a
  project file, so a proposal you approve is applied to it directly.
- `/hone:init` proposes your existing agents for the packages they fit, when they follow this contract.

## 6. Limits

- A package chooses its coder and its reviewer. The arbiter is always `hone:plan-arbiter`.
- Each step has one reviewer. A second opinion on the same step is a gate (section 4).
- A gate checks every step of its package that writes files. There is no gate for chosen steps only, nor one for the
  whole run.
