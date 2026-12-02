---
name: doctor
description: Check that hone can do its work in this project (configuration, Claude Code settings, the stores, the runs, and errors its hooks and the SessionEnd archive logged instead of showing them), explain each problem and how to fix it, and apply the fixes that are hone commands once the user agrees. Never edits settings or code.
disable-model-invocation: true
allowed-tools:
  - Bash(hone *)
---

# hone doctor

You find out why hone does not work as it should in this project, and help the user fix it. `hone doctor` does the
checking; you explain its findings and apply only the fixes that are `hone` commands, after the user agrees. You do
not edit settings, configuration or code.

## 1. Run the doctor

Run `hone doctor` from the project. If the shell says `hone` is not found, the plugin was installed or enabled in this
session and its command reaches the PATH only after a restart: run `sh "${CLAUDE_PLUGIN_ROOT}/bin/hone" doctor`
instead, and tell the user to restart Claude Code so that hone's skills can run it. Run that way, the command may stay
inside Claude Code's sandbox: a warning that origin cannot be reached can then come from the sandbox, not the network.

The report has a section per area. Each finding is `[  OK]`, `[WARN]` (hone works, but something is off or will go
wrong later) or `[FAIL]` (part of hone does not work), and each WARN and FAIL has a `fix:` line. The exit code is 1
when any finding is FAIL.

## 2. Report

Write in the user's language. If every finding is OK, say so in one line and stop.

Otherwise list the FAIL findings first, then the WARN ones. For each: what is wrong, what it breaks for the user (a
run that is not archived cannot teach a retro anything; reports a hook lost are missing from the metrics; the sandbox
stops hone from writing its stores), and the fix. Leave out the OK findings, except when one explains a problem.

For an entry of the error log, say what the failure cost, as its fix line says, and when it last happened: the doctor
shows the errors of the last 14 days, so one whose cause is fixed (a setting, a missing folder) keeps showing until
then.

## 3. Fix

Sort the fixes into two groups and say which is which:

- **Fixes you can apply:** `hone finish --status done` (a finished run that is not archived), `hone start` (progress
  left from an archived run beside a new plan), `hone publish` (a store with changes no commit holds, or commits that
  are not pushed) and `hone import-storage <folder>` (the store of a project that moved: ask first whether the
  project did move from the path the finding names). Ask once for all of them; apply them only after the user
  agrees, and show what each printed. Deleting an old store is the user's.
- **Fixes for the user:** everything else. A change to Claude Code's settings (`permissions.allow`,
  `sandbox.excludedCommands`, a hook of the project's own) is the user's to make: show the exact JSON to add and the
  file it goes in, as the fix line names them, and never edit a settings file yourself. The same holds for
  `.claude/hone.json`, `.gitignore` and files git tracks in `plans/`, a missing agent or skill, git and Python: say
  what to change, or suggest `/hone:init` when the configuration is wrong.

A settings change takes effect in a new session: say so when you show one.

## 4. Check again

After you applied fixes, run the doctor again and show what changed. When the user made changes of their own, offer to
run it again once they are done; after a settings change, that is in a new session.
