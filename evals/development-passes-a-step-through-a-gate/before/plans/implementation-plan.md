# Implementation Plan: reject a discount outside 0–100 percent

- Source: Fast Track: apply_discount must reject a percent below 0 or above 100
- Packages: shop / none
- Type: fix
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | A percent outside 0–100 raises ValueError | AC-1 | architect | CLAUDE.md: invalid input raises ValueError | clamping to 0–100: it hides a wrong promotion instead of reporting it |

## 2. Contract

`apply_discount(total_cents, percent)` keeps its signature and its rounding. It raises `ValueError` when `percent` is
below 0 or above 100; 0 and 100 are valid.

`python3 -m shop <total in cents> <percent>` prints the discounted total and exits with 0. For a percent that
`apply_discount` rejects it prints one line, `error: <the ValueError's text>`, on stderr and exits with 2.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/discount.py, shop/__main__.py, tests/test_discount.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Reject a percent outside 0–100

- **Covers:** AC-1, AC-2, AC-3
- **Depends on:** none
- **Writes:** shop/discount.py, shop/__main__.py, tests/test_discount.py
- **Removes:** none
- **Do:** in `apply_discount`, raise `ValueError` naming the percent when `percent` is below 0 or above 100, before
  any arithmetic; say so in its docstring. In `shop/__main__.py`, turn that error into the line and the exit code of
  section 2.
- **Tests:** -1 and 101 each raise ValueError; 0 leaves the total unchanged; 100 makes it 0. `main` with 150 percent prints
  the error line.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- An active promotion in data/promotions.json has a percent outside 0–100: report it; do not change the data.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a percent below 0 or above 100 raises ValueError | a mistyped promotion that gives money away or raises the price | — | S1 |
| AC-3: the command reports a rejected percent on stderr and exits with 2 | a script that goes on with a wrong price | — | S1 |
| AC-2: 0 and 100 percent stay valid | promotions that change nothing or make an order free | — | S1 |

## 7. Out of scope

Rounding, fractional percents, the promotions data and the callers of `apply_discount`.
