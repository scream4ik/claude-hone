# shop

Orders, refunds and parcels of a small web shop. Python 3, standard library only.

- Money is an int number of cents, never a float.
- Run the tests with `python3 -m unittest discover -s tests -t .`

## Where code goes

- `shop/services/` holds one service class per module, named `<name>_service.py`.
- A helper that several services use has a module of its own in `shop/services/`. It never stands beside a service
  class.
- Only `shop/clock.py` reads the current time. Everything else calls `clock.now()`.
- `shop/store.py` imports nothing from `shop/services/`.
