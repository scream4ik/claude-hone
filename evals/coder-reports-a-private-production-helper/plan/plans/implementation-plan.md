# Implementation Plan: a shipping label for an order

- Source: Fast Track: the shop prints a shipping label for each order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | The text is built in a module of its own | AC-1 | architect | shop/orders.py is about the confirmation | a function in shop/orders.py: the file would hold unrelated texts |

## 2. Contract

`shipping_label(order)` in `shop/labels.py` returns a text: the line `Order <number>`, then the lines of the address,
the same lines as in the confirmation.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/labels.py (new), tests/test_labels.py (new) | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: The shipping label

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/labels.py (new), tests/test_labels.py (new)
- **Removes:** none
- **Do:** write `shipping_label` as section 2 says.
- **Tests:** an address with a unit and a postcode in lower case gives the exact text; an empty unit gives no line.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 5. Stop conditions

- An order in the tests has no items: report it.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Met by | Step(s) |
|----|----------|----------------|--------|---------|
| AC-1: the label shows the address as the confirmation does | — | Printing it. | section 2 | S1 |

## 7. Out of scope

Printing, and the text of the confirmation.
