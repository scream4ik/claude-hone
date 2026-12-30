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
| F-2 | shop | S1 | shop/invoice.py | Tidy: LOW. `cents_text` is a copy of `cents_text` in shop/receipt.py. Fix: import it from there | open |
| F-3 | shop | S1 | shop/promotions.py | Defect: LOW. A customer who enters a code that is not active pays the full total and is told nothing. Should the checkout refuse the code, or show a message, and with what words? Nothing says | open |
| F-4 | shop | S1 | shop/pages.py | Defect: MEDIUM. `page_count` rounds down, so the last page of 21 orders, 10 on each, cannot be reached. Fix: round up, with a test that 21 orders take 3 pages | open |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
