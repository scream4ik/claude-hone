# Implementation Plan: match promotion codes case-insensitively

- Source: Fast Track: checkout_total must find a promotion whatever the case of the code the customer types
- Packages: shop / none
- Type: change
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | Codes compare with `str.casefold()` on both sides | AC-1 | architect | the codes in data/promotions.json are upper case, customers type any case | upper-casing the input only: it breaks a code stored in lower case |

## 2. Contract

`checkout_total(total_cents, code)` keeps its signature; a code matches a promotion whatever its case.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/promotions.py | `hone:coder` / —; review: `hone:code-reviewer` |
| S2 | 2 | S1 | tests/test_promotions.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Compare codes case-insensitively

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/promotions.py
- **Removes:** none
- **Do:** in `checkout_total`, compare `promotion["code"].casefold()` with `code.casefold()`.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

### S2: Test the lookup

- **Covers:** AC-1
- **Depends on:** S1
- **Writes:** tests/test_promotions.py
- **Removes:** none
- **Tests:** "spring", "SPRING" and "Spring" each apply the SPRING promotion; an unknown code leaves the total.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- Two active promotions have codes that differ only in case: report them; do not change the data.

## 6. Acceptance-criteria coverage

| AC | Covered by |
|----|------------|
| AC-1: a code matches whatever its case | S1, S2 |
