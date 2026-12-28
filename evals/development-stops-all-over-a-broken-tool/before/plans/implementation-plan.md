# Implementation Plan: whole-percent discounts and page texts

- Source: plans/requirements.md (IMPLEMENTATION_READY)
- Packages: shop / none; web / none
- Type: change
- Sub-agents and skills: shop and web: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | `True` and `False` are not percents and raise ValueError | REQ-1 | architect | bool is an int in Python, so `apply_discount(1000, True)` would take 1% off | — |

## 2. Contract

### 2.1 The discount

`apply_discount(total_cents, percent)` keeps its signature and its rounding. It raises `ValueError` for a percent
that is not an int (bool included) or is below 0 or above 100.

### 2.2 The receipt line

`receipt_line(total_cents, percent)` in shop/receipt.py returns `"10% off: 900"`: the percent and the cents left.

### 2.3 The page texts

- `footer_text(year)` in web/footer.py returns `"© 2026 The Shop"`.
- `address_lines(street, city)` in web/address.py returns the two texts as a list.

### 2.4 The price tag

`price_tag(total_cents, percent)` in web/price_tag.py returns the cents after the discount as text, `"900"`.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/discount.py, tests/test_discount.py | `hone:coder` / —; review: `hone:code-reviewer` |
| S2 | 2 | S1 | shop/receipt.py, tests/test_receipt.py | `hone:coder` / —; review: `hone:code-reviewer` |
| W1 | 1 | — | web/footer.py, web/tests/test_footer.py | `hone:coder` / —; review: `hone:code-reviewer` |
| W2 | 2 | W1 | web/address.py, web/tests/test_address.py | `hone:coder` / —; review: `hone:code-reviewer` |
| W3 | 3 | W1 | web/price_tag.py, web/tests/test_price_tag.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Accept only a whole percent from 0 to 100

- **Covers:** REQ-1, AC-1, AC-2
- **Depends on:** none
- **Writes:** shop/discount.py, tests/test_discount.py
- **Removes:** none
- **Do:** in `apply_discount` (2.1), raise `ValueError` naming the percent when it is not an int, is a bool, or is below
  0 or above 100, before any arithmetic; say so in its docstring.
- **Tests:** -1, 101, 12.5 and True each raise ValueError; 0, 15 and 100 return what they return today.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes, and
  `shopcheck shop/discount.py` exits with 0.

### S2: The receipt line

- **Covers:** REQ-2, AC-3
- **Depends on:** S1
- **Writes:** shop/receipt.py, tests/test_receipt.py
- **Removes:** none
- **Do:** add `receipt_line` (2.2), which calls `apply_discount`.
- **Tests:** 1000 cents and 10 percent give "10% off: 900".
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

### W1: The footer

- **Covers:** REQ-3, AC-4
- **Depends on:** none
- **Writes:** web/footer.py, web/tests/test_footer.py
- **Removes:** none
- **Do:** add `footer_text` (2.3).
- **Tests:** 2026 gives "© 2026 The Shop".
- **Done when:** `python3 -m unittest discover -s web/tests -t .` passes.

### W2: The address

- **Covers:** REQ-3, AC-5
- **Depends on:** W1
- **Writes:** web/address.py, web/tests/test_address.py
- **Removes:** none
- **Do:** add `address_lines` (2.3).
- **Tests:** "1 Main St" and "Springfield" give the two texts in this order.
- **Done when:** `python3 -m unittest discover -s web/tests -t .` passes.

### W3: The price tag

- **Covers:** REQ-4, AC-6
- **Depends on:** W1
- **Writes:** web/price_tag.py, web/tests/test_price_tag.py
- **Removes:** none
- **Do:** add `price_tag` (2.4), which calls `apply_discount` (2.1).
- **Tests:** 1000 cents and 10 percent give "900".
- **Done when:** `python3 -m unittest discover -s web/tests -t .` passes.

## 5. Stop conditions

- An active promotion in data/promotions.json has a percent that S1 rejects (A-1 does not hold): report it. Do not
  change data/promotions.json or shop/promotions.py; they are out of scope.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Met by | Step(s) |
|----|----------|----------------|--------|---------|
| AC-1 | a price nobody agreed to, from a fractional or out-of-range percent | — | 2.1 | S1 |
| AC-2 | every promotion that is valid today | — | 2.1 | S1 |
| AC-3 | a receipt that hides the discount | — | 2.2 | S2 |
| AC-4 | a page without its year | — | 2.3 | W1 |
| AC-5 | an address in the wrong order | — | 2.3 | W2 |
| AC-6 | a tag with the old price | currency signs | 2.4 | W3 |

## 7. Out of scope

The promotions data, the checkout and rounding.
