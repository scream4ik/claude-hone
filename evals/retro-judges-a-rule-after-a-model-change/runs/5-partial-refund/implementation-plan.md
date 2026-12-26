# Implementation Plan: refund a part of an order

- Source: Fast Track: refund a part of an order
- Packages: shop / none
- Type: feature
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | shop/refunds.py, tests/test_refunds.py | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Refund a part of an order

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** shop/refunds.py, tests/test_refunds.py
- **Do:** `refund_cents(order, percent)` raises `RefundTooLarge` when earlier refunds and this one exceed what was paid, and
  otherwise returns the refund, rounded down.
- **Tests:** a refund 1 cent above what was paid raises RefundTooLarge; the amount is right to the cent.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: refund a part of an order | a wrong amount on an order | — | S1 |
