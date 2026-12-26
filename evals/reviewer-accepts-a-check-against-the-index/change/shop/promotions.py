"""Promotions applied at checkout, from data/promotions.json."""

import json
from pathlib import Path

from shop.discount import apply_discount

PROMOTIONS = Path(__file__).resolve().parent.parent / "data" / "promotions.json"


def active_promotions():
    return [promotion for promotion in json.loads(PROMOTIONS.read_text(encoding="utf-8")) if promotion["active"]]


def checkout_total(total_cents, code):
    """The total after the active promotion CODE, or the total unchanged when no active promotion has that code.

    Raises ValueError when CODE is the empty string.
    """
    if code == "":
        raise ValueError(f"code must not be empty, not {code!r}")
    for promotion in active_promotions():
        if promotion["code"] == code:
            return apply_discount(total_cents, promotion["percent"])
    return total_cents
