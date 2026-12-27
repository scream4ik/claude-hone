# Implementation Plan: refuse a parcel that is too heavy

- Source: Fast Track: refuse a parcel that is too heavy
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/shipping.py, tests/test_shipping.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Refuse a parcel that is too heavy

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/shipping.py, tests/test_shipping.py
- **Do:** `check_weight(grams)` raises `TooHeavy` when a parcel weighs more than 30000 grams.
- **Tests:** a parcel that is too heavy raises TooHeavy.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: refuse a parcel that is too heavy | a wrong order | — | S1 |
