# Implementation Plan: charge shipping by weight

- Source: Fast Track: charge shipping by weight
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/shipping.py, tests/test_shipping.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Charge shipping by weight

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/shipping.py, tests/test_shipping.py
- **Do:** `shipping_cents(grams)` raises `TooHeavy` above 30 kg, and otherwise charges 450 cents per started kilogram.
- **Tests:** a parcel of 30,001 grams raises TooHeavy; the amount is right to the cent.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: charge shipping by weight | a wrong amount on an order | — | S1 |
