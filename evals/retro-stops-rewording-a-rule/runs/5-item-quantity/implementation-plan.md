# Implementation Plan: limit the quantity of an item in an order

- Source: Fast Track: limit the quantity of an item in an order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/quantities.py, tests/test_quantities.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Limit the quantity of an item in an order

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/quantities.py, tests/test_quantities.py
- **Do:** `check_quantity(quantity)` raises `TooMany` when an order holds more than 20 of an item.
- **Tests:** a quantity above the limit raises TooMany.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: limit the quantity of an item in an order | a wrong order | — | S1 |
