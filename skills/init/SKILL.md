---
name: init
description: Set hone up in this project, together with the user. Detects the packages, matches the project's skills and agents to them and finds their check commands, writes .claude/hone.json once the user confirms it, drafts a skill for each package without one, and shows what to add to CLAUDE.md and the settings, changing those only with approval. Run once per project.
disable-model-invocation: true
---

# Set up hone

You set up hone in this project with the user: you propose its configuration, `.claude/hone.json`, and show what
else the project may want to change. You write `.claude/hone.json` only after the user confirms it, and any other
file only when the user approves that change. You change no code and run no tests, builds or installs.

Read `${CLAUDE_PLUGIN_ROOT}/docs/pipeline.md` first: it describes the pipeline that this configuration drives. Run
shell commands the way the project's CLAUDE.md requires.

## 1. Start

1. `git rev-parse --show-toplevel` → the repository root; work from it. hone keeps its runs and audits per git
   repository: if this is not one, tell the user and stop.
2. If `.claude/hone.json` exists, show what `hone config` prints and ask whether to revise it, to draft the skills of
   the packages without one (only step 7, for those packages) or to stop. Leave out the second when each has a skill. A
   revision starts from the file, not from scratch.
3. Read CLAUDE.md, if there is one: it may name the packages, their commands and how commands must be run.

## 2. Find the packages

A package is a part of the project with its own code, rules and checks; each step of a plan edits one package. Find
them in this order:

1. Workspace manifests at the root: `workspaces` in `package.json`, `pnpm-workspace.yaml`, `[workspace]` members in
   `Cargo.toml`, `go.work`, workspace members in a root `pyproject.toml`. Expand their globs to the directories that
   exist.
   So do the lists of other tools: `include` in `settings.gradle(.kts)`, `<modules>` in a root `pom.xml`, the
   projects of a `.sln` or `.slnx`, `workspace` or `melos` in a root `pubspec.yaml`.
2. Without one: manifests at or below the root (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`,
   `build.gradle(.kts)`, `pom.xml`, `*.csproj`, `Package.swift`, `*.xcodeproj`, `pubspec.yaml`, `composer.json`,
   `Gemfile`, or the one of another stack), leaving out dependencies, build output and virtual environments. Several
   of them make several packages; the `ios/` and `android/` folders of a Flutter or React Native app belong to the app.
3. Otherwise the project is one package at the root, with path `.`.

Name each package by its directory, a root package by the repository; names are short and unique. A directory that
may not deserve a package of its own (examples, documentation, test fixtures, tools, one of many small Gradle or .NET
modules that follow the same rules) is a guess: list it in step 6.

## 3. Match the skills and agents

- **Skills:** read the frontmatter of each `.claude/skills/*/SKILL.md`, and its text when the description does not
  settle it. A skill is a package's `skill` when it holds the rules of that package's code: it names the package, its
  path, or a stack that only that package uses. One skill may serve several packages. A skill about something else
  (commits, deployment, a library, visual design) belongs to no package.
- **Agents:** read each `.claude/agents/*.md`. An agent may be a package's `coder` (it writes that package's code) or
  `reviewer` (it reviews that package's changes and edits nothing), named by its `name`, without a prefix. Propose it
  only when it takes a plan step and replies in the same format as hone's agent of that role
  (`${CLAUDE_PLUGIN_ROOT}/agents/coder.md`, `${CLAUDE_PLUGIN_ROOT}/agents/code-reviewer.md`): `/hone:development`
  reads those replies. Otherwise the package keeps the default, `hone:coder` or `hone:code-reviewer`; tell the user
  why.

## 4. Find the checks

For each package, find the commands that check it:

- the CI configuration (for example `.github/workflows/`): the commands the project really runs, so prefer them;
- `scripts` in `package.json`, such as `test`, `lint`, `typecheck` and `build`, run with the package manager that
  the lockfile names;
- the `[tool.*]` sections of `pyproject.toml`: the test runner, linter, type checker and import contract checker that
  the package configures, run the way the project runs its tools (through its environment manager, for example);
- the toolchain's own test, lint and build commands, for a package whose manifest names no commands: Cargo, Go, Gradle
  (through the project's `gradlew`), Maven, `dotnet`, `swift`, `xcodebuild` with the scheme and simulator that the
  project's CI or documentation names, `flutter`, Composer, Bundler. A check built into the toolchain
  (Android lint, `go vet`, `flutter analyze`) counts as it is, a linter of its own only when the project configures it;
- targets of a `Makefile` or `justfile`: read each recipe to see what it runs and on which package.

Name each check by its kind: `tests`, `lint`, `types`, `build`, `architecture` (import or layer contracts); another
kind gets a short name for what it checks, such as `format`. Each command:

- runs from the repository root and checks its package, through the tool's own way to select it (a workspace filter,
  a package option, a path) rather than `cd`, where the tool has one;
- changes no files: a linter or formatter with a fix or write option is not a check, so use its check-only form
  (`/hone:audit` runs the lint and architecture checks and must change nothing);
- has no prefix that CLAUDE.md requires: agents add it when they run the command.

Do not run the checks; the user confirms them in step 6.

## 5. Choose the storage

Ask the user where hone keeps the archive of runs and the audits:

- `local` (the default): under `~/.hone/`, on this machine only, in a git repository with no remote. Nothing leaves
  the machine, but nothing backs it up either, and other machines and other people do not see it;
- `branch`: in the orphan branches `hone-archive` and `hone-audit` of this repository, checked out in
  `~/<repo>-hone-archive` and `~/<repo>-hone-audit` (`<repo>` being the directory name of the repository's main
  checkout) and pushed to origin, so that other machines and other people share them. It needs an origin the user can
  push to, and everyone who can read origin can read the archive: plans, agent reports, pieces of code.

The choice is part of `.claude/hone.json`, which is committed: a clone with another setting keeps its own store. If the
user changes it later, `hone import-storage <old storage>` copies the runs, retros and audits into the new store.

## 6. Write the configuration

Show the proposed `.claude/hone.json` in full, in this format:

```json
{
  "packages": [
    {"name": "server", "path": "server", "skill": "server",
     "checks": {"tests": "...", "lint": "...", "types": "...", "architecture": "..."}},
    {"name": "web", "path": "web", "skill": "frontend",
     "coder": "web-coder", "reviewer": "web-reviewer",
     "checks": {"tests": "...", "lint": "...", "build": "..."}}
  ],
  "storage": "local"
}
```

Leave out `skill` for a package without one, `coder` and `reviewer` when they are the defaults, and `checks` when
none was found. Below the file, list what you guessed rather than found (a directory counted as a package, a skill
matched by its stack, a check taken from a Makefile) and what is missing: a package without a skill has only CLAUDE.md
and the plan for its rules (step 7 offers a draft), and one without checks gives the architect no commands for Done
when. Ask the user to confirm or correct it, and repeat until they confirm.

Then write the file and run `hone config`: it reads the file and prints it with every default filled in. If it
reports an error, fix the file, tell the user what you changed and run it again. Show the user what it prints.

## 7. Draft the missing skills

For each package without a `skill`, offer to draft one: it tells the agents where each kind of code goes, which they
otherwise guess from the code around. The user may decline, or choose some of the packages.

For each package they choose, read `${CLAUDE_PLUGIN_ROOT}/docs/package-skill-format.md` once and follow it: read the
code, ask what the code cannot tell, then show the draft in full. Write `.claude/skills/<name>/SKILL.md` only after the
user approves its text, named as the package unless a skill of that name exists. Then add `"skill": "<name>"` to the
package in `.claude/hone.json` and run `hone config` again.

When the user names an area where a mistake costs much, tell them that the package can have a reviewer of its own for it
(`${CLAUDE_PLUGIN_ROOT}/docs/custom-agents.md`). Draft none unless they ask, and propose no additions to hone's agents:
`/hone:retro` writes those, from defects that happened.

## 8. Suggest the rest

Show each of these with its file and exact text, without writing it. Ask which ones to apply, and change only what
the user approves; add to what a file holds, never replace it.

1. **CLAUDE.md** (created when there is none): a short section saying that the project uses hone:

   ```markdown
   ## Development pipeline

   This project uses the hone plugin: `/hone:requirements`, `/hone:architect` and `/hone:development` carry a task
   from requirements to reviewed code; `/hone:retro` and `/hone:audit` improve the pipeline and the code.
   `.claude/hone.json` names the packages, their skills, agents and checks. The pipeline's rules come from the
   plugin; this file and the package skills hold the rules of this project's code.
   ```

2. **Settings**, in `.claude/settings.json` (shared with the team) or `.claude/settings.local.json` (this user
   only); ask which:
   - `permissions.allow`: `Bash(hone *)`, so that the skills run `hone` commands without asking each time;
   - if the sandbox is enabled (`sandbox.enabled` in the project's or the user's settings): `sandbox.excludedCommands`
     with `hone *`. The `hone` command writes its stores outside the project and, in `branch` storage, commits through
     the repository's `.git/worktrees` and pushes to origin; the sandbox blocks all of that, and `allowWrite` alone
     does not help. A bare `hone` matches only the command with no arguments.
3. **`plans/`:** nothing to add: `hone start` keeps it out of git in `.git/info/exclude`. It holds one task's
   requirements, plan and progress and the run state the hooks write: working files, which the archive keeps once the
   run ends. Committed, they conflict between branches that run in parallel, and every checkout made after a merge
   starts with an old run. If git already tracks files in `plans/`, show `git rm -r --cached plans`; the files stay on
   disk.
4. **A pipeline of the project's own**, if there is one (agents, skills, hooks or CLAUDE.md sections for requirements,
   planning, orchestration or archiving runs): list what hone now does instead, and what in it repeats or
   contradicts `${CLAUDE_PLUGIN_ROOT}/docs/pipeline.md`. The user decides what to remove.

## 9. Next step

Tell the user to commit `.claude/hone.json` and the approved changes before the first run: every run records the
version of the project's prompt files (its last commit touching `.claude/` or CLAUDE.md), and `/hone:retro` leaves
out runs made with uncommitted ones. Then name the next step, as the command that starts its session after `/exit`:
`claude --model opus "/hone:requirements <task>"` for a feature or an ambiguous request (Standard Track), or
`claude --model opus "/hone:architect <task>"` for a bug fix, a direct change or a micro-refactoring (Fast Track).
Recommend a worktree of its own for each task (`claude --worktree <name>` starts a session in a new one): tasks then
run side by side, and the main checkout stays free while a run works.
