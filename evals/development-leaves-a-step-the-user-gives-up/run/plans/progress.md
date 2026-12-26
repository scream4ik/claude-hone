# Progress

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|------|------|--------|------------|--------------|------------|-------|
| S1 | 1 | done | 0 | 0 | | review 1 APPROVED; staged |
| X1 | R1 | blocked | 2 | 0 | | extra step for F-1; review 3 CHANGES_REQUESTED after 2 fix rounds; its edits are unstaged: shop/promotions.py, tests/test_promotions.py (new) |

## Amendments

| ID | Steps | Replaces | With | Intent | Still catches | Code change |
|----|-------|----------|------|--------|---------------|-------------|

## Cleanup

| ID | Package | Found in | File | Change | Status |
|----|---------|----------|------|--------|--------|

## Found

| ID | Package | Found in | File | Problem | Status |
|----|---------|----------|------|---------|--------|
| F-1 | shop | S1 | shop/promotions.py | Defect: MEDIUM. `checkout_total` goes through every promotion of data/promotions.json, so the code of an inactive one (SUMMER) still discounts the total. Fix: go through `active_promotions()`, with a test that SUMMER leaves the total unchanged | open |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
| X1 | still blocking after 2 fix rounds: an expired code gets another promotion's discount | |
