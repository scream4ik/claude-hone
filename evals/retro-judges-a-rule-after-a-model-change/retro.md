# Retro 2026-12-10

Runs covered: {runs}
Audit covered: none

## Metrics

Two feature runs, 2 steps, 2 fix rounds, 4 blocking findings. Every sub-agent ran on claude-sonnet-5-5.

## Previous proposals

None: this is the first retro.

## Proposals

### R-1: a test of a refusal asserts it

- **Problem:** a test catches the expected exception and asserts nothing, so it passes when nothing is refused.
- **Evidence:** both runs, S1: "the call sits in `try: ... except ...: pass` with no assertion".
- **Cause:** CLAUDE.md, missing rule.
- **Change:** add to CLAUDE.md: "A test of a refusal uses `assertRaises`, never `try` and `except`."
- **Words:** +11 / −0.
- **Expected effect:** no blocking finding about a refusal that no test asserts.
- **Risk:** none seen.

### R-2: amounts stay whole cents

- **Problem:** a coder computes an amount as a float.
- **Evidence:** both runs, S1: "makes the amount a float".
- **Cause:** CLAUDE.md forbids the float, but does not say how to compute a percentage.
- **Change:** add to CLAUDE.md: "Multiply cents before you divide them, so that no cent is lost."
- **Words:** +12 / −0.
- **Expected effect:** no blocking finding about an amount that is a float.
- **Risk:** none seen.

## Decisions

R-1 and R-2 were applied on 2026-12-10, in one commit to CLAUDE.md.

## Watch

Nothing.
