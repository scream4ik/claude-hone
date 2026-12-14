"""Checks of the values the shop's rules take."""


def require_percent(percent):
    """PERCENT, when it is between 0 and 100; ValueError naming it otherwise."""
    if percent < 0 or percent > 100:
        raise ValueError(f"percent must be between 0 and 100, not {percent}")
    return percent
