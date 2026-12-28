"""The shop's command: `python3 -m shop <total in cents> <percent>` prints the discounted total."""

import sys

from shop.discount import apply_discount


def main(args):
    total_cents, percent = map(int, args)
    print(apply_discount(total_cents, percent))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
