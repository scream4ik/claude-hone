# Implementation Plan: show a price with its currency

- Source: Fast Track: prices on the order page read "€12.50", not "1250"
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/prices.py, tests/test_prices.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Format a price in euros

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/prices.py, tests/test_prices.py
- **Do:** `format_price(cents)` returns the amount in euros with two decimals and a leading "€".
- **Tests:** 1250 → "€12.50"; 5 → "€0.05"; 0 → "€0.00".
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a price shows as euros with two decimals | a customer misreading a price | negative amounts | S1 |
