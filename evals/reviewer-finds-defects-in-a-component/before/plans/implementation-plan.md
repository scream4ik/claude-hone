# Implementation Plan: search the orders while typing

- Source: Fast Track: the staff find an order by typing a part of its number or of the customer's name
- Packages: web / none
- Type: feature
- Sub-agents and skills: web: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 1. Decisions

| ID | Decision | Refines | By | Why | Rejected |
|----|----------|---------|----|-----|----------|
| P-001 | The search runs on every change of the text | AC-1 | architect | the staff see the orders at once | a search button: one more press for every search |

## 2. Contract

`src/OrderSearch.tsx` exports `OrderSearch()`: a text field labelled "Search orders", the line "N orders" and the list of
the orders found, newest first as the service returns them. Beside each order is a text field for a note of the staff,
labelled "Note for <id>"; the note is not saved in this task. `searchOrders` of `src/orders.ts` stays as it is.

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | src/OrderSearch.tsx (new), src/OrderSearch.test.tsx (new) | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Search the orders while typing

- **Covers:** AC-1, AC-2
- **Depends on:** none
- **Writes:** src/OrderSearch.tsx (new), src/OrderSearch.test.tsx (new)
- **Removes:** none
- **Do:** write the component as section 2 describes it. It searches with `searchOrders` on every change of the text and shows "Loading" until the answer is there.
- **Tests:** typing a text shows the orders found and their number; "Loading" shows until the answer is there.
- **Done when:** `npm test` and `npm run check` pass.

## 5. Stop conditions

- `searchOrders` has to change: report it.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: the list shows the orders of the typed text | an order that is not found | — | S1 |
| AC-2: the line tells how many orders there are | a list that looks complete and is not | — | S1 |

## 7. Out of scope

Saving the notes, and the page that will show the component.
