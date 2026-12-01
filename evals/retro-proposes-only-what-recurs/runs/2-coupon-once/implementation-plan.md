# Implementation Plan: limit a coupon to one use per customer

- Source: Fast Track: a customer can redeem each coupon once
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/coupons.py, tests/test_coupons.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Refuse a second use of a coupon

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/coupons.py, tests/test_coupons.py
- **Do:** `redeem(coupon, customer_id)` records the use and raises `CouponUsed` when that customer has used the
  coupon before.
- **Tests:** a first use succeeds; a second use by the same customer raises CouponUsed; another customer can still
  use it.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a customer redeems a coupon at most once | a coupon shared online and used again and again | — | S1 |
