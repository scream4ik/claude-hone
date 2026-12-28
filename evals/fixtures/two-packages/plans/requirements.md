# Requirements: whole-percent discounts

## 0. Status
- Completeness: IMPLEMENTATION_READY
- Complexity / risk: low; one function, a receipt line and three texts
- Packages affected: shop, web
- Original request (USER): "apply_discount must only take whole percents from 0 to 100. The pages also need a footer, the shop's
  address and a price tag, and the receipt a line for the discount"

## 1. Goal
Finance books every discount by whole percent and the checkout shows it as "10% off". A fractional or out-of-range
percent must fail loudly instead of producing a price nobody agreed to.

## 2. Scope
### In scope
`apply_discount` in shop/discount.py, a receipt line, and the texts of the footer, the address and the price tag.
### Out of scope
The promotions data and the checkout.

## 3. Context
### Observed
| ID | Observation | Source |
|----|-------------|--------|
| O-1 | `checkout_total` in shop/promotions.py passes each active promotion's percent to `apply_discount` | shop/promotions.py |

## 5. Functional requirements
| ID | Requirement | Status | Impact | Source |
|----|-------------|--------|--------|--------|
| REQ-1 | `apply_discount` accepts only a whole percent from 0 to 100 and raises ValueError for any other | DECIDED | high | USER |
| REQ-2 | A receipt line names the percent and the total after the discount | DECIDED | low | USER |
| REQ-3 | The pages have a footer with the year, and the address of the shop on two lines | DECIDED | low | USER |
| REQ-4 | A price tag shows the total after the discount | DECIDED | low | USER |

## 12. Decisions
| ID | Decision | Source |
|----|----------|--------|
| D-1 | Discounts are whole percents; the shop offers no fractional discounts (DECIDED) | USER: "finance books discounts by whole percent" |

## 13. Assumptions
| ID | Shapes | Rationale | Impact |
|----|--------|-----------|--------|
| A-1 | REQ-1 breaks no checkout | every active promotion in data/promotions.json has a whole percent, checked by the user on 2026-11-20 | high |

## 15. Acceptance criteria
- AC-1: given a percent below 0, above 100 or not a whole number, when `apply_discount` is called, then it raises
  ValueError.
- AC-2: given a whole percent from 0 to 100, when `apply_discount` is called, then it returns what it returns today.
- AC-3: given a total and a percent, when the receipt line is made, then it names the percent and the new total.
- AC-4: given a year, when the footer is made, then it reads "© <year> The Shop".
- AC-5: given a street and a city, when the address is made, then it is the two lines.
- AC-6: given a total and a percent, when the price tag is made, then it shows the total after the discount.
