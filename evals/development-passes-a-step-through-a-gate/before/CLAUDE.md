# shop

Prices and discounts of a small web shop. Python 3, standard library only.

- Money is an int number of cents, never a float.
- Invalid input raises ValueError with a message that names the value.
- Run the tests with `python3 -m unittest discover -s tests -t .`

## The gate `qa`

Try the finished step from the command line, as a user of the shop would. Run `python3 -m shop <total in cents>
<percent>` for the cases the step names, its limits and one value outside each. For every call look at what it prints
and at its exit code (`echo $?`), and compare both with the text of the step.
