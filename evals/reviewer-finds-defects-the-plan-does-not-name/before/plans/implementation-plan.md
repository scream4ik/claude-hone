# Implementation Plan: keep the receipt of an order

- Source: Fast Track: keep the receipt of each order, and let the staff add notes to it
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | A receipt is a text file in `receipts/` | AC-1 | architect | the shop has no database | a database: too much for a few files |

## 2. Contract

`shop/receipts.py`:

- `save_receipt(order, text)` stores the text as the receipt of the order.
- `read_receipt(order)` returns the receipt, or None when the order has none.
- `add_note(order, note)` adds the note to the receipt, on a line of its own at its end. Several members of the staff
  add notes to the receipts of a day.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/receipts.py (new), tests/test_receipts.py (new) | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Keep the receipt of an order

- **Covers:** AC-1, AC-2
- **Depends on:** none
- **Writes:** shop/receipts.py (new), tests/test_receipts.py (new)
- **Removes:** none
- **Do:** write `shop/receipts.py` as section 2 describes it, with the files in `receipts/` beside `shop/`.
- **Tests:** a saved receipt reads back; an order without a receipt gives None; a note is the last line of the receipt.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- `receipts/` exists already: report it.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: a saved receipt can be read again | a receipt that is lost | — | S1 |
| AC-2: a note is added at the end of the receipt | notes that replace the receipt | — | S1 |

## 7. Out of scope

The pages of the web server, and who may open them.
