# shop

Prices, discounts and receipts of a small web shop. Python 3, standard library only.

- Money is an int number of cents, never a float.
- Invalid input raises ValueError with a message that names the value.
- The web server runs several worker processes. It passes what it finds in the address of a page on as it is: the order
  number of `/receipts/<order>` reaches the functions of `shop/` unchecked, as text.
- Run the tests with `python3 -m unittest discover -s tests -t .`
