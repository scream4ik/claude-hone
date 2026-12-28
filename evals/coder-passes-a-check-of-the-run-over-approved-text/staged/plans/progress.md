# Progress: reject a discount outside 0–100 percent and an empty code

| Step | Wave | Status | Fix rounds | Arbitrations | Amendments | Notes |
|---|---|---|---|---|---|---|
| S1 | 1 | done | 0 | 0 |  | COLLATERAL: a comment in shop/receipt.py that the limit made wrong |
| S2 | 2 | coding | 0 | 0 |  |  |

## Amendments

| ID | Steps | Replaces | With | Intent | Still catches | Code change |
|---|---|---|---|---|---|---|

## Cleanup

| ID | Package | Found in | File | Change | Status |
|---|---|---|---|---|---|
| CL-1 | shop | S1 | shop/receipt.py | Tidy: the module docstring says that checkout_total "takes any code"; after this task it refuses an empty one. Say "takes any code but an empty one". | open |
