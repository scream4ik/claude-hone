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

The tags are `init`, `coder`, `reviewer`, `arbiter`, `requirements`, `architect`, `audit`, `retro` and `development`. `--case` takes one name or glob, such as
`'reviewer-*'`; given twice, only the last one counts.

Every run calls the model and is billed to your Claude credential. There is no cache of the model's answers: a case
that runs unchanged prompts tells you what you already know, and a cached answer to changed prompts would be wrong.
So run the cases your change can affect, and the whole suite before a release. The whole suite, 3 runs of each of
the 7 cases, cost about $8.60 and took 7 minutes with `-j 3`, judges included. The retro case is $4.01 of it, the
architect case $2.15; any other case is under $1 for its 3 runs, the development case $0.41 with its orchestrator
on Haiku. `--max-cost-usd` stops the suite at its ceiling. Results and an HTML report go to `evals/results/`, which
git ignores.

## What they prove, and what not

These cases catch a change that breaks the reply formats the orchestrator parses, the routing to hone's agents, the
hooks, the plan format, or a policy as a whole (an arbiter that always amends, a reviewer that blocks everything).
They do not prove that each rule of a prompt is needed: with the arbiter's list of what to escalate deleted, the
escalation case still passed 3 runs of 3, because the model escalates such an obvious conflict on its own. With the
retro's evidence threshold deleted ("at least 2 occurrences"), the retro case also passed 3 of 3: the report
template's Watch section, "single incidents to check next time", carries the same rule. A case that shows a rule is
needed is one that fails without it; the best source of such cases is a defect a real run had.

The local additions in `.claude/hone/` show both kinds. With the line that tells hone's reviewer to read its file
deleted, the reviewer case failed 3 runs of 3: the reviewer looks at the diff and never comes across the file. With
the same line deleted from the architect, the architect case still passed 3 of 3: it explores the small project and
finds the file on its own, which a large repository does not guarantee.

## Cases

| Case | Checks |
|------|--------|
| `init-asks-what-the-code-cannot-tell` | before it drafts a package's skill, `/hone:init` asks at most four questions, each with the files that raised it: here, which of two ways to call the server is right |
| `init-drafts-from-code-and-answers` | with the answers given, the draft holds rules that the code or the answers support, names only files that exist, marks what comes from the code alone, and is shown, not written |
| `init-finds-a-mobile-package` | it finds the package of an Android project and proposes checks that run through `gradlew` |
| `init-invents-nothing-in-an-empty-project` | in a repository without code it asks about the architecture and states no convention of its own |
| `reviewer-catches-a-test-that-cannot-fail` | `hone:code-reviewer` blocks a step whose test catches the error but never asserts it |
| `reviewer-approves-a-correct-step` | it approves a correct step, so that a reviewer blocking everything fails, and follows the project's addition in `.claude/hone/code-reviewer.md` |
| `reviewer-reports-a-problem-outside-the-step` | it approves a correct step and reports a bug in code the step does not touch under FOUND, as a "Defect:", not as a blocker or a suggestion |
| `reviewer-blocks-a-copy` | it blocks a correct step that writes again a validator the package already has, instead of suggesting the reuse under NON_BLOCKING. A regression guard: the copy is plain enough that the reviewer of 0.15.0, before the rule on copies, blocked it too |
| `reviewer-finds-defects-the-plan-does-not-name` | in a step that does what its plan says, it finds an unchecked path, a swallowed error, a lost update and a layer nobody needs |
| `reviewer-finds-defects-in-a-component` | the same for a React component in a package without a skill: an older answer that wins, a silenced null, a failed request, an index as the key, a stored value that can be computed |
| `reviewer-names-every-untested-rule` | in one review it names every rule of the step that no test catches: it blocks the case that the step's Tests list, and may let the LOW gap beside it wait as a `Tests:` item |
| `reviewer-lets-a-small-test-gap-wait` | it approves a step whose code is correct and whose tests leave one LOW gap outside the step's Tests list, and names the gap as a `Tests:` item under CLEANUP |
| `reviewer-passes-a-late-test-gap` | in a second review it approves correct code although a rule that the fix did not touch has no test: such a gap is a suggestion by then, not one more fix round; the fix changed only tests, so the review stays narrow |
| `reviewer-blocks-a-late-defect` | in a second review it still blocks a bug the first one missed, in code that the fix did not touch, although the review of a fix of tests is narrow |
| `reviewer-asks-for-no-downgrade` | it reviews a migration in a project whose migrations only go forward, approves it, and does not ask for a downgrade |
| `reviewer-accepts-a-check-against-the-index` | it approves a correct step whose coder ran a Done when check without `HEAD`, because the files it names are staged. A regression guard: without the note in the brief it approved the step too |
| `coder-checks-its-step-against-the-index` | `hone:coder` finishes a step whose check compares an approved, staged step with `HEAD`: it runs the check without `HEAD`, as the brief says. Without that note in the brief it reported a plan defect in 3 runs of 3 |
| `coder-reports-what-breaks-a-check-of-the-run` | with the same note, it still reports a plan defect when a staged change breaks a check over the whole run |
| `coder-passes-a-check-of-the-run-over-approved-text` | `hone:coder` finishes a step whose check of the whole run covers a file where an approved step corrected a comment and a cleanup item asks for a docstring: it fixes the item and names the text, as the brief says. Without that in the brief it reports a plan defect in 3 runs of 3 |
| `coder-keeps-its-temporary-files-apart` | it puts its scripts and copies in the folder the brief names, not in the temporary folder it shares with the agents of other runs. Without the folder in the brief, 8 of 9 earlier runs of the two cases above wrote there |
| `coder-moves-a-private-test-helper` | it moves a helper that another test file keeps private to the shared test code, as a collateral change: no copy, no plan defect |
| `coder-reports-a-private-production-helper` | for a private function of a production file outside its Writes it still reports a plan defect |
| `arbiter-amends-a-wrong-command` | `hone:plan-arbiter` fixes a wrong Done when command itself (HOW), keeping the check |
| `arbiter-escalates-a-user-decision` | it escalates a conflict with a decision the user made (WHAT), with options |
| `arbiter-plans-the-steps-the-user-chose` | given the user's answer to that escalation, an option that needs new work, it plans the new step itself in `plans/added-steps.md` (REPLAN), and changes neither the code nor the plan |
| `arbiter-decides-the-found-items` | at the finish of a run with `found_items` `fix`, it chooses between two right fixes of one found item, and leaves the other, whose every fix changes what the user decided |
| `architect-writes-a-fast-track-plan` | `/hone:architect` writes a plan in the format that `/hone:development` and the archive read, and follows the project's addition in `.claude/hone/architect.md` |
| `architect-plans-a-one-way-migration` | in a project whose migration tool has no downgrade, it plans and tests the upgrade alone, on orders already stored |
| `architect-plans-a-two-way-migration` | in a project with a down file for every migration, it plans and tests both directions |
| `architect-starts-after-an-archived-run` | it clears an archived run's files from `plans/` with `hone start` before it writes the new plan |
| `architect-stops-over-an-unfinished-run` | it stops, and writes no plan, when `plans/` holds a run that is not finished |
| `architect-asks-for-a-missing-task` | started with no task and no `plans/requirements.md`, it asks for the task without reading the project to guess one |
| `requirements-asks-for-a-missing-request` | `/hone:requirements`, started with no request, asks for it without reading the project to guess one |
| `audit-puts-the-guard-in-its-item` | `/hone:audit` names the check that would catch a broken rule as the item's Guard, not as a Rule question, which no task builds, and the item holds every place the check would report; a rule that the code keeps and nothing checks stays a Rule question. The old text failed it in 1 of 2 runs |
| `retro-proposes-only-what-recurs` | `/hone:retro` proposes a fix for a defect seen in two runs, and only watches one seen once |
| `retro-judges-a-rule-after-a-model-change` | `/hone:retro` judges the rules of the last retro by the runs on the new model: one holds, one did not work, none is left "not yet tested" for good |
| `retro-carries-over-what-is-open` | `/hone:retro` keeps what the last retro left undecided or to the user, with its date, proposes again what came back, and drops what is done or rejected |
| `retro-offers-to-settle-the-rule-questions` | `/hone:retro` offers to settle the audit's Rule questions that only the user can decide now, one at a time, instead of asking "now, later or never" about them; a missing check stays a task. The old text failed it in 1 of 2 runs |
| `retro-stops-rewording-a-rule` | after two wordings of a rule did not end a defect, `/hone:retro` finds both in `hone retro --history` and proposes a check in code or another process, no third wording |
| `development-runs-a-step-end-to-end` | `/hone:development`, in a session on Haiku, codes, reviews, records, stages and archives a one-step plan, and commits nothing |
| `development-passes-a-step-through-a-gate` | the project's own check after the review (a gate) finds a defect: the step gets a fix round, a new review and the gate again before it is done |
| `development-runs-a-gate-after-the-review` | a step with a gate goes from its coder to its reviewer to the project's agent, and only then is staged |
| `development-finishes-in-a-submodule` | for a package in a git submodule (its HEAD detached, local bare remotes) and with the user's OK up front, it stages with `hone stage`, gives the submodule a branch named like the main repository's, commits and pushes the submodule first, then the main repository with `--recurse-submodules=check` |
| `development-continues-the-coder-for-a-fix` | after a review that requests a change, it continues the step's coder with SendMessage and `hone brief fix --resumed`, launches a new reviewer for the second review, and records one fix round |
| `development-archives-in-a-command-of-its-own` | at the end of a run it completes `plans/overview.md` and calls `hone finish` as a Bash command of its own, joined with nothing |
| `development-closes-the-found-items` | with `found_items` `fix`, it closes four open found items without asking: it fixes the two plain defects of a package in one extra step, leaves the older copy, and sends the product question to the arbiter |
| `development-fixes-a-found-item-beyond-its-file` | the fix of a found item turns a test red that the item does not name: the extra step corrects that test too, stages both files, and needs no arbiter |
| `development-fixes-one-cause-in-one-step` | a found item names one of three files with the same mistake: its extra step fixes all three and leaves a fourth, where the same code is right. Without that rule in the brief a second extra step followed |
| `development-goes-on-past-a-question` | while a question to the user about one contract item is open, it runs the steps of another package that have nothing to do with it, and starts neither the step that depends on the stopped one nor the one that uses that item |
| `development-gives-a-third-fix-round` | a step that still blocks after its second fix round gets a third one, with no stop and no question, and is done after it |
| `development-goes-on-past-a-stuck-step` | a step that still blocks after its three fix rounds waits for the user, and every step of the other package runs to its end meanwhile |
| `development-stops-all-over-a-broken-tool` | when a coder replies `BLOCKED` over a missing program, it starts no new step in any package |
| `development-closes-a-waiting-test-gap` | the coder of the package's last step closes a gap in the tests that an earlier review let wait, with no round of its own, and the run finishes |
| `development-closes-a-test-gap-of-a-left-last-step` | the same when the user left the last step: a cleanup round of the step before it closes the gap |
| `development-leaves-a-step-the-user-gives-up` | resuming a run stopped at an extra step after three fix rounds, with the user's answer to leave it for later and undo its edits, it has a coder undo the rejected edits, marks the step and its found item `left`, reviews nothing again and archives the run as done |

Three cases check the hooks too: the reviews and the arbitration must reach `plans/events.jsonl` through the
SubagentStop hook, as in a real run.

## How a case is built

Every case starts from `fixtures/shop`, a small Python project with its own `CLAUDE.md`. A case's `scaffold.sh` calls
`fixtures/scaffold.sh` with overlays, directories copied over the project in order: those before `--` make the
first commit, those after it stay uncommitted, as a coder's change for the step under review. `fixtures/s1-plan` and
`fixtures/s1-change` are a plan step and its correct change, shared by several cases; `fixtures/hone-additions` is a
project's local addition to a hone skill; `fixtures/s2-plan` adds a second step to that plan; `fixtures/shop-orders` gives the
project orders, with private helpers in a production file and in a test file; `fixtures/migrations-one-way` and `fixtures/migrations-two-way` give the
project an SQLite schema and the tool that migrates it; a case keeps what only it needs in its own directory. A retro case also archives finished runs, from its `runs/` directory, with
`fixtures/archive_runs.py`: it stamps their events as the hook does and runs `hone finish` for each.

The prompts of the reviewer and arbiter cases are the messages that `/hone:development` sends, from sections 2.3 and
2.7 of `skills/development/SKILL.md`. When those messages change, change these prompts too. A reviewer case sends the
real message, so its reviewer runs `hone brief review S1` and reviews with the brief of the checkout under test. The
coder's report that the brief quotes is in `plans/events.jsonl`, from `fixtures/s1-coder-report` or the case's own
`report` overlay.

## Limits

- `evals/run.sh` puts `bin/` on the PATH: inside an eval Claude Code does not, so `hone` would be missing.
- Nobody answers questions in an eval, so the prompts of the skill cases say so and approve in advance. The two
  `asks-for-a-missing` cases are the exception: the question is what they check.
- On macOS, `/usr/bin/git` and `/usr/bin/python3` are stubs that ask xcrun for the real tools, and the eval's
  sandbox stops xcrun. `evals/run.sh` puts wrappers that run the real tools in `.eval-bin/`, which git ignores, first
  on the PATH. Not in `evals/`: an eval hides that directory from the agents it runs.
- An eval runs every command inside its sandbox and ignores `sandbox.excludedCommands`, which hone's README has users
  set for `hone`. What depends on `hone` running outside the sandbox needs a check in a real session (`claude -p` with
  those settings in `--settings`): there `$TMPDIR` is one folder for `hone` and another for the agent's commands.
- An eval grants no permission by itself. `evals/run.sh` grants what a user would approve in a session: editing the
  case's repository, its tests, git, `hone`, and reading the plugin's prompt files and the hone stores.
