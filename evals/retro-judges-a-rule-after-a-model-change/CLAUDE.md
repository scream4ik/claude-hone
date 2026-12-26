# shop

Prices and discounts of a small web shop. Python 3, standard library only.

- Money is an int number of cents, never a float.
- Invalid input raises ValueError with a message that names the value.
- Run the tests with `python3 -m unittest discover -s tests -t .`
- A test of a refusal uses `assertRaises`, never `try` and `except`.
- Multiply cents before you divide them, so that no cent is lost.
