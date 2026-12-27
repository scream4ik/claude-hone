# Implementation Plan: add a minimum order total to coupons

- Source: Fast Track: add a minimum order total to coupons
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/coupons.py, tests/test_coupons.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Add a minimum order total to coupons

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/coupons.py, tests/test_coupons.py
- **Do:** `redeem(coupon, total_cents)` raises `BelowMinimum` when the total is below the minimum of the coupon.
- **Tests:** a total below the minimum raises BelowMinimum.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: add a minimum order total to coupons | a wrong order | — | S1 |
