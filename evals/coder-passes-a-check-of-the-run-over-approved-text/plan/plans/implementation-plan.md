# Implementation Plan: reject a discount outside 0–100 percent and an empty code

- Source: Fast Track: apply_discount must reject a percent below 0 or above 100, and checkout_total an empty
  code
- Packages: shop / none
- Type: fix
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | A percent outside 0–100 raises ValueError | AC-1 | architect | CLAUDE.md: invalid input raises ValueError | clamping to 0–100: it hides a wrong promotion instead of reporting it |
| P-002 | An empty code raises ValueError | AC-3 | architect | CLAUDE.md: invalid input raises ValueError | the total unchanged, as for an unknown code: the caller forgot the code |

## 2. Contract

`apply_discount(total_cents, percent)` keeps its signature and its rounding. It raises `ValueError` when `percent` is
below 0 or above 100; 0 and 100 are valid.

`checkout_total(total_cents, code)` keeps its signature. It raises `ValueError` with the message
`code must not be empty, not ''` when `code` is the empty string; an unknown code still leaves the total unchanged.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/discount.py, tests/test_discount.py | `hone:coder` / —; review: `hone:code-reviewer` |
| S2 | 2 | S1 | shop/promotions.py, tests/test_promotions.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Reject a percent outside 0–100

- **Covers:** AC-1, AC-2
- **Depends on:** none
- **Writes:** shop/discount.py, tests/test_discount.py
- **Removes:** none
- **Do:** in `apply_discount`, raise `ValueError` naming the percent when `percent` is below 0 or above 100, before
  any arithmetic; say so in its docstring.
- **Tests:** -1 and 101 each raise ValueError; 0 leaves the total unchanged; 100 makes it 0.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

### S2: Reject an empty code

- **Covers:** AC-3
- **Depends on:** S1
- **Writes:** shop/promotions.py, tests/test_promotions.py (new)
- **Removes:** none
- **Do:** in `checkout_total`, raise the `ValueError` of section 2 when `code` is the empty string, before the
  promotions are read; say so in its docstring.
- **Tests:** an empty code raises ValueError with the exact message; an unknown code leaves the total unchanged.
- **Done when:**
  - `python3 -m unittest discover -s tests -t .` passes.
  - `git diff --exit-code HEAD -- data shop/receipt.py tests/test_receipt.py` prints nothing: the whole task leaves
    the promotions data and the receipt as they were before the run.

## 5. Stop conditions

- An active promotion in data/promotions.json has a percent outside 0–100: report it; do not change the data.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a percent below 0 or above 100 raises ValueError | a mistyped promotion that gives money away or raises the price | — | S1 |
| AC-2: 0 and 100 percent stay valid | promotions that change nothing or make an order free | — | S1 |
| AC-3: an empty code raises ValueError | a checkout that forgot to send the code | an unknown code (P-002) | S2 |

## 7. Out of scope

Rounding, fractional percents, the receipt and the promotions data.
