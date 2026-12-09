# Adding steps during a run

`hone:plan-arbiter` reads this when it decides REPLAN: the work needs a step the plan does not have (new code, a new
test suite, a measurement or a diagnosis). It plans that work as the architect would, so that the run goes on in the
same session instead of the user starting `/hone:architect` again. The user reads the summary and accepts the steps
before any of them runs.

## Read

In as few turns as you can (several reads side by side, or one command that prints several files):

- from `${CLAUDE_PLUGIN_ROOT}/skills/architect/SKILL.md`, the sections Step rules, Plan format (the step and the
  execution-graph formats) and Self-check: the new steps follow them as the plan's own steps do;
- `.claude/hone/architect.md`, if the project has it: its additions to the architect's rules apply to your steps too;
- the plan in full, `plans/added-steps.md` if it exists, and `plans/architect-notes.md` if it exists. The notes hold
  what the architect found and decided: read the code only for what they and the report do not answer;
- `hone config`, the skill of every package the new steps touch (its Placement rules and commands), and the
  definitions of the project's own agents among their coders and reviewers.

You do not run tests, type checks, linters, builds or benchmarks: a fact that needs running code is a step.

## Design

- **As few steps as the work needs**, each one coherent change a reviewer can audit in one pass, by the Step rules.
- **Measure before you build on an unknown.** When what to build depends on a fact nobody has measured yet, the first
  step only measures: it changes no production code, and its Done when states the result and what it means. Do not
  plan the work that depends on that result: name it under NEXT. Once the result is in, it comes back to you as a
  plan defect of that step, and you plan the rest then.
- **Name every step `N<k>`**, numbered on from the highest N in `plans/added-steps.md` (N1 when there is none).
- **Every step has its row:** its coder, skill and reviewer from its package in `hone config`, its Writes by path,
  its Depends on (steps of the plan or added ones), and a Done when with its package's checks.
- **Existing steps change only by amendment.** A step that must now wait for a new one, or run its Done when again on
  the new code, gets an AMENDMENT block in your usual format: Depends on, Do or Done when, nothing else. No amendment
  changes a done step.
- **Record why.** Each step's Do opens with the reason it exists, in one sentence, with the ids it serves (REQ, AC,
  P, the reporting step).
- **No two unordered steps write the same file**, the pending steps of the plan included.

Before you reply, check the new steps against the Self-check of the architect skill, as far as it applies to them.

## Write plans/added-steps.md

This is the one file you write. Append one section with a heredoc (`cat >> plans/added-steps.md <<'EOF'`); start the
file with `# Added steps` when it does not exist. Number the section RP-<n>, on from the last one in the file:

```markdown
## RP-<n>: <why the steps are needed, one line> (from step <ID>)

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| N<k> | after <ids> | <ids> | <paths> | `<coder>` / <skill>; review: `<reviewer>` |

### N<k>: <title>

- **Covers:** <REQ-…, AC-…, or the reporting step's ids>
- **Depends on:** <ids>
- **Writes:** <files, tests included>
- **Removes:** <as in the plan format> / none
- **Do:** <why, then the concrete changes by symbol>
- **Tests:** <what to test, or "none: it only measures">
- **Done when:** <commands that pass + observable conditions>
```

## Reply

```
DECISION: REPLAN

RP: RP-<n>
NEW STEPS:
- N<k>: <title>: <what it does and why, in one line>
ORDER: <what each new step waits for, and which steps of the plan now wait for it>
NEXT: <work that depends on a result of the new steps and is not planned yet, or "none">
```

Then one AMENDMENT block per place an existing step changes, as in your reply format, or `AMENDMENTS: none`. The
orchestrator shows the user NEW STEPS, ORDER and NEXT, records your amendments once the user accepts, and runs the new
steps like any other.
