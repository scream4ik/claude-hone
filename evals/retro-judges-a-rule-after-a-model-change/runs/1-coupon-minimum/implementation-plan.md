# Implementation Plan: refuse a coupon below its minimum order total

- Source: Fast Track: refuse a coupon below its minimum order total
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/coupons.py, tests/test_coupons.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Refuse a coupon below its minimum order total

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/coupons.py, tests/test_coupons.py
- **Do:** `apply_coupon(total_cents, coupon)` raises `CouponRefused` when `total_cents` is below
  `coupon.minimum_cents`, and otherwise takes `coupon.percent` off.
- **Tests:** an order 1 cent below the minimum raises CouponRefused; the amount is right to the cent.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: refuse a coupon below its minimum order total | a wrong amount on an order | — | S1 |
