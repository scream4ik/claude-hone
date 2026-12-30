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
| F-1 | shop | S1 | shop/pages.py | Defect: MEDIUM. `page_count` rounds down, so the last page of 21 orders, 10 on each, cannot be reached. Fix: round up, with a test that 21 orders take 3 pages | open |

## Stops

| Step | Reason | Resolution |
|------|--------|------------|
