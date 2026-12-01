# Implementation Plan: refuse a coupon below its minimum order total

- Source: Fast Track: a coupon with a minimum order total is refused for a smaller order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/coupons.py, tests/test_coupons.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Refuse a coupon below its minimum

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/coupons.py, tests/test_coupons.py
- **Do:** `apply_coupon(total_cents, coupon)` raises `CouponRefused` when `total_cents` is below
  `coupon.minimum_cents`.
- **Tests:** an order 1 cent below the minimum is refused; an order at the minimum is not.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a coupon is refused for an order below its minimum | a discount the shop did not offer | — | S1 |
