# Implementation Plan: reject a discount outside 0–100 percent, and discount the shipping

- Source: Fast Track: apply_discount must reject a percent below 0 or above 100; add a discount on the shipping
  with the same limits
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | A percent outside 0–100 raises ValueError | AC-1 | architect | CLAUDE.md: invalid input raises ValueError | clamping to 0–100: it hides a wrong promotion instead of reporting it |

## 2. Contract

`apply_discount(total_cents, percent)` keeps its signature and its rounding. It raises `ValueError` when `percent` is
below 0 or above 100; 0 and 100 are valid.

`shop/shipping.py`: `shipping_total(shipping_cents, percent)` returns SHIPPING_CENTS reduced by PERCENT percent, by calling
`apply_discount`. It raises `ValueError` when `shipping_cents` is below 0.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/discount.py, tests/test_discount.py | `hone:coder` / —; review: `hone:code-reviewer` |
| S2 | 2 | S1 | shop/shipping.py, tests/test_shipping.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Reject a percent outside 0–100

- **Covers:** AC-1, AC-2
- **Depends on:** none
- **Writes:** shop/discount.py, tests/test_discount.py
- **Removes:** none
- **Do:** in `apply_discount`, raise `ValueError` naming the percent when `percent` is below 0 or above 100, before
  any arithmetic; say so in its docstring.
- **Tests:** -1 and 101 each raise ValueError; 0 leaves the total unchanged; 100 makes it 0. The percent is checked in
  one place: only `shop/discount.py` raises ValueError.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

### S2: Discount the shipping

- **Covers:** AC-3
- **Depends on:** S1
- **Writes:** shop/shipping.py, tests/test_shipping.py
- **Removes:** none
- **Do:** add `shop/shipping.py` with `shipping_total` as section 2 states it. It leaves the check of the percent to
  `apply_discount`.
- **Tests:** -1 and 101 percent each raise ValueError; 999 at 10 percent gives 900; -1 cents raises ValueError.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- An active promotion in data/promotions.json has a percent outside 0–100: report it; do not change the data.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a percent below 0 or above 100 raises ValueError | a mistyped promotion that gives money away or raises the price | — | S1 |
| AC-2: 0 and 100 percent stay valid | promotions that change nothing or make an order free | — | S1 |
| AC-3: a shipping discount follows the same limits, and a shipping price below 0 raises ValueError | a shipping price that pays the customer | — | S2 |

## 7. Out of scope

Rounding, fractional percents, the promotions data and the callers of `apply_discount`.
