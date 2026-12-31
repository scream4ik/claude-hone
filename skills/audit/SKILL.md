---
name: audit
description: Audit the project's packages for refactoring work and write a backlog the hone pipeline can execute, as a dated report in the hone audit directory. Carries over open items of the previous audit and skips areas it found fine that have not changed since. Read-only apart from the report; run by the user.
disable-model-invocation: true
argument-hint: "[package ...]"
model: opus
effort: high
allowed-tools:
  - Edit(~/.hone/**)
  - Edit(~/*-hone-audit/**)
  - Read(~/.hone/*/hone-audit/**)
  - Read(~/*-hone-audit/**)
  - Bash(hone *)
---

# Refactoring audit

Audit this repository for refactoring work and write a backlog that the hone pipeline can execute. You change no
code: you read, judge, verify and write one report.

Packages to audit: $ARGUMENTS. None named means every package in `hone config`.

If the project has `.claude/hone/audit.md`, read it before anything else: it holds the project's additions to these
instructions, which `/hone:retro` writes. Follow them as part of these instructions.

## Context

- `hone config` lists the packages, each with its name, path, skill and checks.
  `${CLAUDE_PLUGIN_ROOT}/docs/pipeline.md` describes the pipeline that acts on your report: `/hone:requirements`
  reads it whole and turns its open items and bugs into one task, and the architect plans them in your Suggested
  order. They verify your facts against the code and design the change, so give evidence and a target state, not a
  design.
- Audits live in the directory that `hone audit-dir` prints, outside every checkout of the code: no code branch
  carries them, so code searches never find the symbols they quote. Step 1 creates that directory when it is
  missing, and the Finish step commits the report.
- The rules to judge the code by are written down: the project's CLAUDE.md, the layer and Placement rules of each
  package's skill (what a skill says about which package owns which logic included), and the contracts that each
  package's architecture checks enforce. A finding that breaks a written rule names the rule. A finding that rests on
  your judgement says so, and why.
- The pipeline's agents copy the code next to the code they change. A misplaced or duplicated pattern is therefore
  not a local blemish: it is a template the next change will follow. Weigh findings by that.
- `/hone:retro` reads your report as evidence against the pipeline: from the Origin of each item and from the Rule
  questions it finds which agent or skill let a problem in, and proposes changes to them. You do not propose those
  changes; you record where each problem came from, so that `/hone:retro` can.

## Rules for you

- Read-only. Do not edit code, create branches, commit, stash or switch branches in the code checkout. The only file
  you write is the report, and `hone audit-publish` is the only way you commit it.
- Do not run tests, builds or installs: they take long and add nothing here. You may run fast checks that change
  nothing: each package's lint and architecture checks (those of its `checks` in `hone config` that lint or check
  import and layer contracts), git history commands, and `gh pr list` to find the pull request of a commit. Run a lint
  without its fix option; skip a check whose command, or the script it calls, would change files.
- Work from the current code of this checkout only. Do not use `plans/`, other worktrees or archived pipeline runs:
  they describe code as it was. The previous audit, in the audit directory, is the one exception, and only for the
  uses in "Previous audit".
- Out of scope: `.claude/`, CLAUDE.md and the files of the hone plugin (`/hone:retro` reviews them, with this report
  among its evidence), applied database migrations, recorded fixtures, generated files, lockfiles. List any other
  code outside the configured packages under "Not reviewed".
- Refactoring preserves behaviour. Anything wrong in behaviour is a bug: report it under Bugs, not as an item.
- Do not propose rewrites, new libraries or frameworks, new architectural patterns, renames or reformatting for
  taste, or changes "for consistency" with no concrete cost.
- Never give time estimates.

## Previous audit

Find the latest `audit-*.md` in the audit directory. If there is none, this is the first audit: skip this section. If
there is one, take from it its commit, the highest RF id, every item with its Status, and "Checked and fine".

- **Open items** (any Status but `done`): verify each against the current code. Still there → carry it over with
  the same id and fresh evidence; never copy old quotes. Partly fixed → carry over what remains. Gone → list it
  under "Resolved since last audit".
- **Items marked `done`, and those under its "Resolved since last audit"**: check that the problem is really gone. If
  it is still there or came back, reopen it with the same id and say what remains.
- **Checked and fine**: skip an area only when `git log --oneline <previous commit>..HEAD -- <its path>` is empty;
  otherwise review it again. If the previous commit is not in the history, review everything.
- **Packages out of this run's scope**: carry their open items over unchanged, marked "not re-verified".
- New items take ids after the highest previous one. Never reuse an id: tasks in progress refer to them.

The new report replaces the previous one, so it must hold everything that is still open.

## Steps

1. Run `hone audit-dir`. It prints the audit directory and creates it when it is missing. If it fails, stop and tell
   the user the error. Run this and every later `hone` command as a Bash command of its own, with nothing before or
   after it: the sandbox exclusion that lets it write does not cover `cd <folder> && hone ...`. Then record `git rev-parse --short HEAD`, the branch and `git status --short` for the report
   header.
2. Run `hone config`. If an argument names no configured package, stop and tell the user the configured names. Read
   CLAUDE.md, the skill of each package in scope (Placement rules first) and the contracts its architecture checks
   enforce; a package without a skill is judged by CLAUDE.md and its checks. Then the previous audit, as above.
3. Find the hotspots: for each package, the files changed most often in the last 90 days
   (`git log --since="90 days ago" --name-only --format= -- <its path>`, counted). Review hotspots first: a problem in
   a file that changes every week costs more than one in a file nobody touches.
4. Collect static evidence: run each package's lint and architecture checks, as the rules above allow. Each violation
   is a candidate; read the code before you report it.
5. Review one package at a time. Look for:
   - placement: logic in a layer that its skill's Placement rules forbid (a business decision in a handler, CLI
     command, worker, repository or adapter; a calculation in a UI component instead of the module its skill names);
   - duplication: the same rule, constant, validation or transformation in more than one place, within a package or
     across packages. Duplication that a skill rule prescribes (every module repeats the same handling because the
     rule tells each one to) breaks no rule: it is a Rule question of kind wrong, with the number of places and what
     would then live in one place;
   - leftovers: compatibility aliases, shims, dead code, unused exports, parameters or settings, names and comments
     that describe behaviour the code no longer has, and a dependency the package's manifest declares that no file
     imports (grep for its import name; a package used only from a configuration or style file is not a leftover);
   - boundaries: imports against the contracts, a package interface that leaks its internal models, cycles, one
     module that several unrelated features all have to edit. A written import or layer rule that the code keeps but
     no lint or architecture check enforces is a Rule question of kind missing guard;
   - complexity that hides behaviour, only when you can name its concrete cost;
   - test structure that would block refactoring: tests pinned to internals instead of behaviour, tests at the wrong
     level. A missing test is not an item on its own: note it as the safety net of the item it affects.
   Delegate only mechanical searches, such as all call sites of a symbol, to sub-agents. Judge everything yourself.
   Before you start the next package, write what you found in this one into the report file, with the Write or Edit tool
   (the sandbox keeps shell commands out of the audit directory): each item with its places and quotes, and the areas
   that are fine. The packages together do not fit in this conversation, and Claude Code compacts it into a summary that
   loses places and quotes. If it was compacted, read the report file again before you go on.
6. Cross-package pass, when more than one package is in scope: compare each package with the packages it uses (a
   rule or calculation it reimplements instead of taking it from the package that owns it, by the skills' Placement
   rules; a rule a client repeats that its server already owns).
7. Group findings by cause: one rule broken in twelve places is one item with all twelve places. Keep at most 25
   open items, carried-over ones included; if there are more, keep the most valuable and list the rest under
   "Also seen", one line each.
8. Trace the Origin of every quoted place of every item, and of every bug:
   - the commit: `git log -S '<a distinctive line of the quote>' --format='%h %ad' --date=short -- <path>`, its last
     line. If that commit only moved or renamed the code, follow the code to its old path and search again;
   - who wrote it: `agent` when `git log -1 --format='%(trailers:key=Co-Authored-By,valueonly)' <sha>` names Claude,
     `human` otherwise;
   - the pull request and its branch: `gh pr list --state merged --search <sha> --json number,headRefName`. Without
     `gh`, or on another host than GitHub, leave them out of the Origin and go on.
9. Verify before you finish. For every item and bug: open every cited place again, check with grep that every symbol
    exists, check that every quote is verbatim, check that every Origin commit holds the quoted code, check that the
    target state breaks no skill rule, and check that the change really preserves behaviour. Fix or drop anything
    that fails; move behaviour changes to Bugs.

## Report

Write `audit-<YYYY-MM-DD>.md` in the audit directory, in English:

```markdown
# Refactoring audit <YYYY-MM-DD>

Commit: <sha> on <branch>. Working tree: clean | <what was dirty>.
Scope: <packages reviewed>. Not reviewed: <what and why, or "nothing">.
Supersedes: <previous audit file, or "none">.

## Summary

| ID | Title | Package | Kind | Value | Size | Status |
|----|-------|---------|------|-------|------|--------|

Status is `open` for a new item, `carried over` or `reopened` for one from the previous audit.

## Suggested order

<What to do first and why: dependencies, items that unblock others, high-value hotspots. Items that touch the
same files go one after another, not in parallel.>

## Items

### RF-<n>: <title>

- **Package:** <its name in `hone config`> | cross-package (<which>)
- **Kind:** placement | duplication | leftover | boundary | complexity | test-structure
- **Rule:** <CLAUDE.md rule, skill and section, or architecture check; or "judgement: <why>">
- **Evidence:** <each place as path::Symbol, what it does there, and a verbatim quote of at most 3 lines; for more
  than 5 places, the count and the 5 most telling>
- **Origin:** <for each quoted place: `<sha> <date>, agent | human, PR #<n> (<branch>)`, as in step 8; places with
  the same origin share one line; "unknown" when the history does not show it>
- **Why it matters:** <the concrete cost: the bug it invites, the pattern agents will copy, the number of places a
  change must touch; how often the files change, if often>
- **Target state:** <where each piece belongs afterwards, by package, layer and module, by the Placement rules>
- **Guard:** <the check the refactoring adds so that the problem cannot come back unnoticed: an architecture check
  (such as an import contract), a lint rule or a test; where no linter tells the cases apart, a test that reads the
  source can. Search for what the check would report: every such place is part of this item, or the check cannot pass.
  It belongs here even when it checks a whole rule: no task builds a Rule question. Or "none: <why no mechanical check
  catches it>">
- **Behaviour:** unchanged. <What needs care to keep it so, or "nothing special">
- **Safety net:** <tests that pin the behaviour now, or "none: characterisation tests first">
- **Size:** S (1–3 files) | M (4–8 files) | L (more: split into parts, listed)
- **Value:** high | medium | low, with the reason
- **Depends on:** RF-… | none

## Bugs found

<Wrong behaviour found on the way: path::Symbol, the case in which it goes wrong, the evidence, and its Origin as in
step 8.>

## Rule questions

<Places where the code suggests that a skill or CLAUDE.md rule is missing, wrong (it makes the code repeat itself
or go wrong) or contradicts another rule, and written rules that the code keeps but no check enforces. For each: its
kind (missing | missing guard | wrong | contradicts), the rule by file and section or the case no rule covers, and the
items or places that show it. For the user to decide through `/hone:retro`; not tasks.>

## Resolved since last audit

<Items of the previous audit that are gone, with the commit or PR that resolved them when you can tell.>

## Also seen

<Lower-value findings, one line each.>

## Checked and fine

<Areas you reviewed and found in good shape, by path, so that the next audit can skip them while they do not
change.>
```

Value is high when the problem already causes or easily causes a wrong result, when it is a pattern agents will
copy into new code, or when it sits in a hotspot. It is low when it is local, rarely touched and harmless.

## Finish

Commit the report: `hone audit-publish -m "audit: <YYYY-MM-DD>"`. In `branch` storage it also pushes the report; if
it says the commit was not pushed, the commit is safe on the branch and the next publish sends it, or `hone publish`
once origin can be reached; tell the user.

Reply in chat, in the user's language: the path of the report, the summary table, the bugs found, what you could
not review, and whether the report was committed (and, in `branch` storage, pushed).

End with the next steps, as "After an audit" in `${CLAUDE_PLUGIN_ROOT}/docs/pipeline.md` gives them: start
`/hone:requirements` in a fresh session with the prompt of that section, written out with this report's full path
and ready to paste, in a code block; then `/hone:architect` and `/hone:development`; that the user never edits the
report: once the fixes are merged, the next audit itself marks what is fixed; and, when there are Rule
questions, that the next `/hone:retro` takes them up.
