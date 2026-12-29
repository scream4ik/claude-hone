# Progress

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|------|------|--------|------------|--------------|------------|-------|
| S1 | 1 | done | 0 | 0 | | review 1 APPROVED; staged |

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
| F-2 | shop | S1 | shop/pages/ | Defect: LOW. The back button of these pages holds only a picture and has no name, so a screen reader says just "button"; about ten pages have it. Fix: `aria-label="Back"` on each, with a test | open |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
