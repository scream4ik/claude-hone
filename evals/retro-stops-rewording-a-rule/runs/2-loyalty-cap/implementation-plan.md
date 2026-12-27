# Implementation Plan: cap the loyalty points of an order

- Source: Fast Track: cap the loyalty points of an order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/loyalty.py, tests/test_loyalty.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Cap the loyalty points of an order

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/loyalty.py, tests/test_loyalty.py
- **Do:** `points(total_cents)` gives one point per 100 cents, at most 500 points for an order.
- **Tests:** a large order earns 500 points.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: cap the loyalty points of an order | a wrong order | — | S1 |
