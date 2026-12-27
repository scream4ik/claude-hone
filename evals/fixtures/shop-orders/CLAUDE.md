# shop

Prices and discounts of a small web shop. Python 3, standard library only.

- Money is an int number of cents, never a float.
- Invalid input raises ValueError with a message that names the value.
- Run the tests with `python3 -m unittest discover -s tests -t .`
- Code that several modules of `shop/` use is in `shop/shared.py`; code that several test files use is in
  `tests/support.py`. Nothing is written twice.
