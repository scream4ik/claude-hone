# shop

Prices and discounts of a small web shop (`shop/`) and the texts of its pages (`web/`). Python 3, standard library only.

- Money is an int number of cents, never a float.
- Invalid input raises ValueError with a message that names the value.
- Run the shop's tests with `python3 -m unittest discover -s tests -t .` and the pages' tests with
  `python3 -m unittest discover -s web/tests -t .`
- `shopcheck <file>` checks a file of `shop/` against the finance rules. It is a program of the finance team, installed on
  every developer's machine.
