"""The shop's command: `python3 -m shop <total in cents> <percent>` prints the discounted total."""

import sys

from shop.discount import apply_discount


def main(args):
    """Prints the discounted total and returns 0; for a rejected percent prints the error on stderr and returns 2."""
    total_cents, percent = map(int, args)
    try:
        print(apply_discount(total_cents, percent))
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    main(sys.argv[1:])
