# Discounts outside 0–100 percent: what this run will do

## In short
A promotion with a mistyped percent changes the price today: 150 percent makes an order negative, and -10 percent makes
it dearer. After the run the shop refuses such a percent instead of using it. Valid promotions work as before.

## How it will work
1. The checkout looks up the promotion of the customer's code and asks for the discounted total.
2. The discount function checks the percent first. Between 0 and 100, both included, it returns the reduced total,
   rounded down to the cent, as today.
3. Below 0 or above 100 it raises an error that names the percent, and no total is returned.

## What changes in the code
### shop
`apply_discount` checks its percent before any arithmetic. Its signature and its rounding stay.

## The work, in order
1. The check, with tests for both limits and for a value outside each.

## Decisions you may want to question
- **Refuse, or clamp to 0–100?** Refuse. Clamping would hide a wrong promotion instead of reporting it.

## Not included
The promotions already stored are not checked; a wrong one shows up when a customer uses it.
