# Implementation Plan: store the discount of an order

- Source: Fast Track: store with each order the discount it got, in cents; orders stored before have none
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | An order stored before has a discount of 0 | AC-1 | user | no discount was recorded for it | NULL: every reader would have to handle it |

## 2. Contract

The table `orders` gets the column `discount_cents INTEGER NOT NULL DEFAULT 0`. Its other columns keep their values.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | migrations/0002_order_discount.sql, tests/test_migrate.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Add the discount column

- **Covers:** AC-1, AC-2
- **Depends on:** none
- **Writes:** migrations/0002_order_discount.sql, tests/test_migrate.py
- **Removes:** none
- **Do:** add the migration `0002_order_discount.sql`, which adds the column of section 2 to `orders`.
- **Tests:** orders stored under 0001, with the code NULL, '' and 'WELCOME', keep every value and have a discount of 0;
  a new order without a discount has 0; a new order keeps the discount it is stored with; a NULL discount is refused.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

None.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: an order stored before the change keeps its values and has a discount of 0 | the orders already stored | — | S1 |
| AC-2: a new order stores its discount, 0 when none is given, never NULL | sums over discounts | — | S1 |

## 7. Out of scope

Writing the discount at the checkout, and showing it.
