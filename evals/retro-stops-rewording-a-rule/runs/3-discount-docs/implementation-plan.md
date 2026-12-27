# Implementation Plan: describe the discount rules in the README

- Source: Fast Track: describe the discount rules in the README
- Packages: shop / none
- Type: docs
- Sub-agents and skills: shop: coder `hone:coder`, reviewer `hone:code-reviewer`, skill —

## 3. Execution graph

| Step | Wave | Depends on | Writes | Agent / skill |
|------|------|------------|--------|---------------|
| S1 | 1 | — | README.md | `hone:coder` / —; review: `hone:code-reviewer` |

## 4. Steps

### S1: Describe the discount rules in the README

- **Covers:** AC-1
- **Depends on:** none
- **Writes:** README.md
- **Do:** Describe the rules of `shop/discount.py` in README.md.
- **Tests:** none: only a text changes.
- **Done when:** `python3 -m unittest discover -s tests -t .` passes.

## 6. Acceptance-criteria coverage

| AC | Protects | Does not cover | Step(s) |
|----|----------|----------------|---------|
| AC-1: describe the discount rules in the README | a reader who guesses the rules | — | S1 |
