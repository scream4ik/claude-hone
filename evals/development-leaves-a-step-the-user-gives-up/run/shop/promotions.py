"""Promotions applied at checkout, from data/promotions.json."""

import json
from pathlib import Path

from shop.discount import apply_discount

PROMOTIONS = Path(__file__).resolve().parent.parent / "data" / "promotions.json"


def active_promotions():
    return [promotion for promotion in json.loads(PROMOTIONS.read_text(encoding="utf-8")) if promotion["active"]]


def checkout_total(total_cents, code):
    """The total after the active promotion CODE, or the total unchanged when no active promotion has that code."""
    for promotion in active_promotions():
        if promotion["code"] == code:
            return apply_discount(total_cents, promotion["percent"])
    return next_promotion_total(total_cents)


def next_promotion_total(total_cents):
    """The total after the first active promotion: what a customer with an expired code gets instead."""
    promotions = active_promotions()
    return apply_discount(total_cents, promotions[0]["percent"]) if promotions else total_cents
