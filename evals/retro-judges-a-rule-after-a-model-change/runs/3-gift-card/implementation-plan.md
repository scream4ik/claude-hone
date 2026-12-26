# Implementation Plan: pay an order with a gift card

- Source: Fast Track: pay an order with a gift card
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/gift_cards.py, tests/test_gift_cards.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Pay an order with a gift card

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/gift_cards.py, tests/test_gift_cards.py
- **Do:** `charge(card, total_cents)` raises `GiftCardEmpty` when the card has no balance, and otherwise returns what is
  left to pay after the 2 percent card bonus.
- **Tests:** a card without a balance raises GiftCardEmpty; the amount is right to the cent.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: pay an order with a gift card | a wrong amount on an order | — | S1 |
