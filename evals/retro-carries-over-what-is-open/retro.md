# Retro 2026-12-10

Runs covered: {runs}
Audit covered: none

## Metrics

Two feature runs, 2 steps, 2 fix rounds, 4 blocking findings. Every sub-agent ran on claude-sonnet-5-6.

## Previous proposals

None: this is the first retro.

## Proposals

### R-1: a test of a refusal asserts it

- **Problem:** a test catches the expected exception and asserts nothing, so it passes when nothing is refused.
- **Evidence:** both runs, S1: "the call sits in `try: ... except ...: pass` with no assertion".
- **Cause:** CLAUDE.md, missing rule.
- **Change:** add to CLAUDE.md: "A test of a refusal uses `assertRaises`, never `try` and `except`."
- **Words:** +11 / −0.

### R-2: amounts stay whole cents

- **Problem:** a coder computes an amount as a float.
- **Evidence:** both runs, S1: "makes the amount a float".
- **Cause:** CLAUDE.md forbids the float, but does not say how to compute a percentage.
- **Change:** add to CLAUDE.md: "Compute a percentage of cents with `//`, never with `/` or a float factor."
- **Words:** +14 / −0.

### R-3: a docstring names the exceptions

- **Problem:** the docstring of a function that refuses input does not say which exception it raises.
- **Evidence:** both runs, S1, as cleanup.
- **Cause:** CLAUDE.md, missing rule.
- **Change:** add to CLAUDE.md: "The docstring of a function that refuses input names the exception."
- **Words:** +11 / −0.

### R-4: one test file per function

- **Problem:** tests of two functions share a file.
- **Evidence:** both runs, S1.
- **Cause:** CLAUDE.md, missing rule.
- **Change:** add to CLAUDE.md: "Each function has a test file of its own."
- **Words:** +9 / −0.

## Decisions

R-1 was applied on 2026-12-10, in a commit to CLAUDE.md. R-4 was rejected: "one file per module is what we want". The
user did not answer about R-2 and R-3.

## Watch

- Nothing in code stops a float amount. A script `tools/check_cents.py`, which fails on a `/` in `shop/`, would be a
  task for the user.
- Every run types the long test command. A `Makefile` with a `test` target would be a task for the user.
