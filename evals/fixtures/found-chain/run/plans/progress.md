# Progress

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|------|------|--------|------------|--------------|------------|-------|
| S1 | 1 | done | 0 | 0 | | review 1 APPROVED; staged |
| X1 | R1 | done | 0 | 0 | | found item F-1; review 1 APPROVED; staged |
| X2 | R2 | done | 0 | 0 | | found item F-2; review 1 APPROVED; staged |

## Amendments

| ID | Steps | Replaces | With | Intent | Still catches | Code change |
|----|-------|----------|------|--------|---------------|-------------|

## Cleanup

| ID | Package | Found in | File | Change | Status |
|----|---------|----------|------|--------|--------|

## Found

| ID | Package | Found in | File | Problem | Status |
|----|---------|----------|------|---------|--------|
| F-1 | shop | S1 | shop/basket.py | Defect: MEDIUM. `to_save` stores the price a clerk is only trying (`try_price`), so a crash before `end_try` leaves the sale at a price nobody kept. Fix: store the tried line at its price from before the try, with a test | fixed |
| F-2 | shop | X1 | shop/basket.py | Defect: MEDIUM. `receipt_lines` prints a price that is only being tried. Fix: print the tried line at its price from before the try, as `to_save` does, with a test | fixed |
| F-3 | shop | X2 | shop/basket.py | Defect: MEDIUM. `remove` answers a line whose price is being tried at the tried price, so Undo puts it back at a price nobody kept and the sale is stored with it. Fix: in `remove`, answer the price from before the try when `self.tried` names the product, with a test | open |
| F-4 | shop | X2 | shop/promotions.py | Defect: MEDIUM. `checkout_total` goes through every promotion of data/promotions.json, so the code of an inactive one (SUMMER) still discounts the total. Fix: go through `active_promotions()`, with a test that SUMMER leaves the total unchanged | open |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
