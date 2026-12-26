# Implementation Plan: limit a coupon to one use per customer

- Source: Fast Track: limit a coupon to one use per customer
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/redemptions.py, tests/test_redemptions.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Limit a coupon to one use per customer

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/redemptions.py, tests/test_redemptions.py
- **Do:** `redeem(coupon, customer_id, total_cents)` raises `CouponUsed` when that customer has used the coupon
  before, and otherwise returns the discounted total.
- **Tests:** a second use by the same customer raises CouponUsed; the amount is right to the cent.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: limit a coupon to one use per customer | a wrong amount on an order | — | S1 |
