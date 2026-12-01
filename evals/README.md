# hone's evals

The unit tests in `tests/` check hone's code. These evals check its prompts: each case gives a hone agent or skill a
prepared repository, runs it with [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals), and grades
what it does. Run them after changing anything in `skills/`, `agents/` or `docs/pipeline.md`, which includes the
changes `/hone:retro` applies to a development checkout.

```sh
evals/run.sh                                  # every case, 3 runs each
evals/run.sh --tag arbiter --runs 1           # one group, one run each, while you work on it
evals/run.sh -j 3                             # three runs at a time
```

The tags are `reviewer`, `arbiter` and `architect`. `--case` takes one name or glob, such as `'reviewer-*'`; given
twice, only the last one counts.

Every run calls the model and is billed to your Claude credential. There is no cache of the model's answers: a case
that runs unchanged prompts tells you what you already know, and a cached answer to changed prompts would be wrong.
So run the cases your change can affect, and the whole suite before a release. The whole suite, 3 runs of each case,
cost $3.89 and took 5 minutes with `-j 3`; the architect case is half of that. `--max-cost-usd` stops the suite at
its ceiling. Results and an HTML report go to `evals/results/`, which git ignores.

## What they prove, and what not

These cases catch a change that breaks the reply formats the orchestrator parses, the routing to hone's agents, the
hooks, the plan format, or a policy as a whole (an arbiter that always amends, a reviewer that blocks everything).
They do not prove that each rule of a prompt is needed: with the arbiter's list of what to escalate deleted, the
escalation case still passed 3 runs of 3, because the model escalates such an obvious conflict on its own. A case
that shows a rule is needed is one that fails without it; the best source of such cases is a defect a real run had.

## Cases

| Case | Checks |
|------|--------|
| `reviewer-catches-a-test-that-cannot-fail` | `hone:code-reviewer` blocks a step whose test catches the error but never asserts it |
| `reviewer-approves-a-correct-step` | it approves a correct step, so that a reviewer blocking everything fails |
| `arbiter-amends-a-wrong-command` | `hone:plan-arbiter` fixes a wrong Done when command itself (HOW), keeping the check |
| `arbiter-escalates-a-user-decision` | it escalates a conflict with a decision the user made (WHAT), with options |
| `architect-writes-a-fast-track-plan` | `/hone:architect` writes a plan in the format that `/hone:development` and the archive read |

Two cases check the hooks too: the review and the arbitration must reach `plans/events.jsonl` through the
SubagentStop hook, as in a real run.

## How a case is built

Every case starts from `fixtures/shop`, a small Python project with its own `CLAUDE.md`. A case's `scaffold.sh` calls
`fixtures/scaffold.sh` with overlays, directories copied over the project in order: those before `--` make the
first commit, those after it stay uncommitted, as a coder's change for the step under review. `fixtures/s1-plan` and
`fixtures/s1-change` are a plan step and its correct change, shared by several cases; a case keeps what only it needs
in its own directory.

The prompts of the reviewer and arbiter cases are the messages that `/hone:development` sends, from sections 2.3 and
2.7 of `skills/development/SKILL.md`. When those messages change, change these prompts too.

## Limits

- `evals/run.sh` puts `bin/` on the PATH: inside an eval Claude Code does not, so `hone` would be missing.
- Nobody answers questions in an eval, so the architect's prompt approves the plan in advance.
- On macOS, the eval's sandbox stops Apple's `/usr/bin/git`, a stub that asks xcrun for the real git, and the shell
  in an eval always uses that path. The agents then cannot run git and read the files instead of the diff. On Linux
  they run git as usual.
