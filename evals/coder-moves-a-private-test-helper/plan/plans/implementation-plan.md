# Implementation Plan: a packing list for an order

- Source: Fast Track: the shop prints a packing list for each order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | The text is built in a module of its own | AC-1 | architect | shop/orders.py is about the confirmation | a function in shop/orders.py: the file would hold unrelated texts |

## 2. Contract

`packing_list(order)` in `shop/packing.py` returns a text: the line `Pack order <number>`, then one line
`<quantity> x <name>` per item, in the order of the items. An order that is not paid raises `ValueError` with the
message `order <number> is not paid`.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/packing.py (new), tests/test_packing.py (new) | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: The packing list

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/packing.py (new), tests/test_packing.py (new)
- **Removes:** none
- **Do:** write `packing_list` as section 2 says.
- **Tests:** a whole valid order with two different items gives the exact text, in the order of the items; the same
  order with the status `new` raises ValueError with the exact message.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- An order in the tests has no items: report it.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Met by | Step(s) |
|----|----------|----------------|--------|---------|
| AC-1: the packing list names every item of a paid order | — | Printing it. | section 2 | S1 |

## 7. Out of scope

Printing, and the text of the confirmation.
