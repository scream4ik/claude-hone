# The hone pipeline

The rules every hone skill and agent works by. A project adds its own rules (code style, commands, domain) in its
CLAUDE.md and its package skills; where those and this file disagree about the project's code, the project wins;
about how the pipeline runs, this file wins.

## Phases and roles

The user starts each phase with a skill command in a separate, fresh session. Task context and state persist only
through files in the project's `plans/` directory.

- **`/hone:requirements`** (session 1, interactive): elicits scope, resolves uncertainties and writes
  `plans/requirements.md` until its status is `IMPLEMENTATION_READY`.
- **`/hone:architect`** (session 2, interactive): reads `plans/requirements.md`, loads the skills of every affected
  package, writes `plans/implementation-plan.md` and iterates on it with the user until it is approved. It does not
  implement, run tests or launch sub-agents.
- **`/hone:development`** (session 3): executes the approved plan step by step: the step's coder, then the step's
  reviewer; plan defects go to `hone:plan-arbiter`. Keeps its state in `plans/progress.md`, stops only for
  escalations and for the user's OK of added steps, archives the run, and ends by offering a commit, a push and a
  pull request in each git repository it changed. It reports apart what the reviewers found wrong outside the task,
  and fixes only the items the user chooses, as an extra step; with `found_items` `fix`, it closes them all without
  asking.
- **Sub-agents**, launched only by `/hone:development`:
  - the coder of a step (`hone:coder`, or the project's own coder for that package): implements one plan step;
  - the reviewer of a step (`hone:code-reviewer`, or the project's own reviewer for that package): audits the step's
    changes against the plan, the project's rules and the package skill, Placement rules included. Edits nothing;
  - `hone:plan-arbiter`: when a coder reports `PLAN_DEFECT` or a reviewer `PLAN_PROBLEM`, amends the plan's HOW as
    AM-<n> entries in `plans/progress.md`, or escalates WHAT to the user. When the work needs a step the plan does
    not have (new code, a measurement, a diagnosis), it plans that step as the architect would and writes it to
    `plans/added-steps.md`, its only file; the user accepts it in one line before it runs. With `found_items` `fix`
    it also decides found items at the finish.
- **`/hone:retro`** (every few runs, fresh session): reviews the archived runs and the latest audit, finds recurring
  defects of the pipeline and proposes small, evidenced changes to the prompt files. Applies only what the user
  approves.
- **`/hone:audit`** (now and then, fresh session): reviews the packages against their rules and writes a refactoring
  backlog. Edits no code. Its findings are then fixed together, as one task on the Standard Track.
- **`/hone:init`** (optional, once per project): writes the project's `.claude/hone.json`, and drafts a skill for a
  package without one.

## The project's configuration

`.claude/hone.json` describes the project's packages. `hone config` prints it with every default filled in; read it
there, never guess it. A project without the file is one package, the whole repository, with the default agents, no
skill, no checks and local storage; `hone config` says so.

- `packages`: each with `name`, `path`, and optionally `skill` (the project skill that holds the package's rules),
  `coder` and `reviewer` (the agents for its steps; by default `hone:coder` and `hone:code-reviewer`) and `checks`
  (named commands: tests, lint, types, build, architecture checks).
- `storage`: where runs and audits are kept: `local` (default) or `branch` (orphan branches of the repository, pushed
  to origin).
- `plugin_proposals`: what `/hone:retro` offers for a change to an installed hone's own files: `issue` (default), a
  link to a ready issue in the hone repository that the user reviews and submits, or `off`, nothing but what the
  project can apply as an addition.
- `found_items`: what `/hone:development` does at its finish with the problems outside the task that the reviewers
  found: `ask` (default) asks which of them to fix; `fix` asks about none. It fixes the defects in extra steps, what
  those steps' reviews find included, for at most 3 rounds; `hone:plan-arbiter` decides the ones with no plain fix,
  and from round 2 on those in a file where a defect was already fixed, so that one cause gets one fix.
  An extra step also fixes the same mistake in the rest of its package. A fix that would change more than ten files
  the run has not changed is left as a task of its own.
  Tidying (older copies, stale comments), and a defect that only a changed requirement, contract or decision would
  fix, stay as they are, and `hone finish` lists them with the reason.
- `overview`: whether `/hone:architect` also writes `plans/overview.md`, the plan in plain English for the project's
  developers before the work starts (how the feature will work, what changes in the code, the work in order, the
  decisions to question, what to check; format in `docs/overview-format.md`), which `/hone:development` completes at its
  finish with what changed against the plan: `off` (default) or `on`. It is archived with the run
  (`hone show <run> overview.md`).

Commands run the way the project's CLAUDE.md says, for example with a prefix it requires.

## Packages in git submodules

A package's `path` may lie in a git submodule of the main repository. `hone config` gives each package its
`git_root`: `.` for the main repository, or the submodule's path. Everything else stays in the main repository:
`plans/`, the archive and the audits, even when a command runs from inside the submodule. Paths stay relative to the
main repository everywhere, in plans, briefs, reports and `plans/progress.md`.

- `hone changes` lists the unstaged and untracked files of the main repository and of each submodule; `--staged`
  the staged ones; `--all` every `git status --porcelain` line, a submodule's own line in the main repository
  included. `hone stage <paths>` runs `git add` in the repository each path belongs to. `/hone:development` uses
  them in place of git for these checks.
- A step's review brief diffs the submodule's own repository, with paths from the main one, and tells the reviewer
  to run git there as `git -C <submodule>`.
- `hone check-plan` reports a Done when git command that names a submodule's file from the main repository, where git
  does not see it.
- `/hone:doctor` reports a package whose submodule is not checked out, with the `git submodule update --init` that
  fixes it.
- At the finish, each changed submodule gets its own commit, push and pull request first (a detached HEAD gets a
  branch named like the main repository's); then the main repository commits the new submodule commit and pushes
  with `git push --recurse-submodules=check`, which refuses while a submodule commit is not on its remote. The two
  pull requests link each other. Merge the submodule's first; if it is squash- or rebase-merged, its merged commit is
  a new one, so point the main repository's submodule at it before merging the main pull request.

hone supports one level of submodules: a package in a submodule of a submodule is refused by `hone config` and
`/hone:doctor`. `/hone:audit` and `/hone:retro` do not yet look into a submodule's own history.

## Autonomy boundary

The user owns WHAT is built: `plans/requirements.md` (requirements, acceptance criteria, assumptions, DECIDED
decisions) and the contract in section 2 of the plan. The pipeline owns HOW: checks, names outside the contract,
file lists, commands, where logic lives. A HOW defect found during a run is fixed on the spot by `hone:plan-arbiter`,
not by stopping or by returning the plan to the architect; work the plan has no step for is planned in the run by the
same arbiter, and the user only accepts it. Only a defect that touches WHAT, or what a done step had to achieve, is
escalated to the user.

## Coder routing

The architect names the coder of every step in the plan's execution graph, taken from `hone config`; the orchestrator
launches exactly that one. Never leave the choice implicit.

1. **One package per step.** Split steps so that each edits a single package, and tag every step with its coder.
2. **Order by dependency, not by package.** A step depends on another only when it needs that step's code. Steps that
   meet at a frozen contract (plan section 2) run in parallel.
3. **Stay in your lane.** A coder that finds it must edit files outside its step's package or Writes does not edit
   them: it reports the needed change as `PLAN_DEFECT`, and `hone:plan-arbiter` decides.
4. **Review follows the same split.** Each step is reviewed by its package's reviewer, against the skill of the package
   the step touched.
5. **Files outside every package** (root configuration, CI, documentation) go in the Writes of the step whose change
   makes them necessary. A step that touches only such files uses `hone:coder` and `hone:code-reviewer`, and the
   project's CLAUDE.md gives its rules.

## Package skills by phase

A package skill holds the package's rules: layers, Placement rules (where each kind of logic lives), conventions and
commands.

- **Architect:** when a task spans several packages, load the skills of all of them before planning, so that contracts
  and data models align. Apply each skill's Placement rules: the plan names where every business rule lives.
- **Coder:** load the skill of the step's package before creating or editing files. Do not cross package boundaries;
  report the needed change as `PLAN_DEFECT`.
- **Reviewers:** evaluate the changed files against the skill of their package, Placement rules included.
- **Plan arbiter:** load the skill of the step's package, so that amendments follow its Placement rules.
- **Skill workflows run only for the coder.** A skill's task workflow (run tests, final verification, pre-commit) is
  for the coder implementing a step; in a `/hone:development` step, the step's Done when commands take its place, and
  the full suites run in the plan's verification steps. The architect, the reviewers and the plan arbiter read skills
  for their rules and commands, and never run tests, type checks, linters or builds.

## Tracks

- **Standard Track** (features, ambiguous requests): `/hone:requirements` → `/hone:architect` → `/hone:development`,
  each in a fresh session.
- **Fast Track** (bug fixes, direct changes, micro-refactorings): `/hone:architect` with the task, then
  `/hone:development`.

## After an audit

`/hone:audit` changes no code: it writes a report, `audit-<date>.md` in the directory `hone audit-dir` prints. Act
on it like this:

1. **Fix the findings in one task.** Start `/hone:requirements` in a fresh session, with the report's full path
   (`hone audit-dir` prints the directory):

   ```
   /hone:requirements Fix the findings of the audit ~/.hone/shop/hone-audit/audit-2026-12-07.md: every item whose
   Status is open, carried over or reopened, and every bug under Bugs found. Read the whole report, check each
   finding's Evidence against the current code and leave out what is already fixed. Each item's Target state, Guard
   and Behaviour become requirements; keep to its Suggested order. The Rule questions are not part of this task.
   ```

   The audit ends with this prompt for its own report. Then `/hone:architect` and `/hone:development`, as on the
   Standard Track: the architect plans the steps in the Suggested order.
2. **After the merge, leave the report as it is.** The next audit checks each item against the code and lists what was
   fixed under Resolved since last audit.
3. **Leave the Rule questions to `/hone:retro`.** They are not tasks: the next retro reads the latest audit and
   proposes the changes to skills and `CLAUDE.md` for you to approve, and asks about each that you must decide.
4. **Older reports can stay:** hone reads the latest one.

Run `/hone:audit` again once most items are done or the code has moved on: it carries open items over with fresh
evidence and skips the areas it found fine while they do not change.

## Artifact hand-off

1. **`plans/requirements.md` is the source of truth.** The architect bases the plan strictly on it. Only the user
   changes it, through `/hone:requirements`; the pipeline never does.
2. **`plans/implementation-plan.md` is the execution contract.** Coders follow it without unauthorized architectural
   deviations. Nobody edits the plan during a run: defects are fixed as amendments (AM-<n>) in `plans/progress.md`,
   which override the plan text they replace.
3. **`plans/progress.md` is the execution state:** step statuses, amendments, cleanup and found items, and notes of
   the current run. hone writes it.
   `/hone:development` resumes from it after a context reset or in a new session. Every amendment is a defect of the
   plan; recurring kinds become rules for the architect.
4. **Past runs are not context.** Plans, progress files and reports of earlier runs describe code as it was, not as it
   is. Every agent works from the current `plans/` of its own worktree and the current code, never from another
   checkout's `plans/` or from archived runs; only `/hone:retro` reviews past runs, through the `hone` command. Audits
   are snapshots of older code too: read one only when your task names it, and verify what you take from it against
   the current code. The hooks archive finished runs, log sub-agent reports to
   `plans/events.jsonl` and the cost of sessions to `plans/sessions.json`; leave them alone.
5. **Session independence.** Each phase runs in a clean session, so it reads its `plans/*.md` files at the start
   instead of relying on chat history.
6. **Each sub-agent reads its own brief.** A coder or reviewer of `/hone:development` runs `hone brief` for its step:
   the rules of its task (`briefs/` in the plugin), the parts of the plan and the requirements the step needs, the
   amendments and cleanup items that apply, and what the step's earlier sub-agents reported. It reads the plan
   itself only for something the brief does not show. The orchestrator reads only the plan's execution graph and
   sends a few lines that name the step. A fix round continues the step's coder, whose brief then holds only what
   changed; a review after it is a new reviewer, whose brief adds the last review's findings and the diff since.

## Runs, archive and the `hone` command

Every `/hone:development` run is archived when it ends: its plan, progress and sub-agent events (each with its cost),
and the cost of each of its sessions.
The `hone` command is the only way to reach the archive; a hook blocks every other tool from it, so that no agent
works from stale runs. `hone summary` measures runs from the archived files on every call, so a fix to the metrics
applies to every run.

`plans/` holds one task at a time, and git ignores it: a run's files are working state, kept by the archive once the
run ends. Each worktree has its own `plans/`, so tasks run in parallel in worktrees of their own. In one checkout they
run one after another: `/hone:requirements` and `/hone:architect` start with `hone start`, which clears the last run
from `plans/` once it is archived and refuses while it is unfinished, so that a new plan never inherits the progress
of an old one.
