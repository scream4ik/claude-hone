# Implementation Plan: expire a gift card after two years

- Source: Fast Track: expire a gift card after two years
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/gift_cards.py, tests/test_gift_cards.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Expire a gift card after two years

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/gift_cards.py, tests/test_gift_cards.py
- **Do:** `check_expiry(card, today)` raises `Expired` when the card was sold more than 730 days ago.
- **Tests:** an old card raises Expired.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: expire a gift card after two years | a wrong order | — | S1 |
