# Implementation Plan: whole-percent discounts

- Source: plans/requirements.md (IMPLEMENTATION_READY)
- Packages: shop / none
- Type: change
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | `True` and `False` are not percents and raise ValueError | REQ-1 | architect | bool is an int in Python, so `apply_discount(1000, True)` would take 1% off | — |

## 2. Contract

`apply_discount(total_cents, percent)` keeps its signature and its rounding. It raises `ValueError` for a percent
that is not an int (bool included) or is below 0 or above 100.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/discount.py, tests/test_discount.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Accept only a whole percent from 0 to 100

- **Covers:** REQ-1, AC-1, AC-2
- **Depends on:** none
- **Writes:** shop/discount.py, tests/test_discount.py
- **Removes:** none
- **Do:** in `apply_discount`, raise `ValueError` naming the percent when it is not an int, is a bool, or is below 0
  or above 100, before any arithmetic; say so in its docstring.
- **Tests:** -1, 101, 12.5 and True each raise ValueError; 0, 15 and 100 return what they return today.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- An active promotion in data/promotions.json has a percent that S1 rejects (A-1 does not hold): report it. Do not
  change data/promotions.json or shop/promotions.py; they are out of scope.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1 | a price nobody agreed to, from a fractional or out-of-range percent | — | S1 |
| AC-2 | every promotion that is valid today | — | S1 |

## 7. Out of scope

The promotions data, the checkout and rounding.
