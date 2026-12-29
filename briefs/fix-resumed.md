You fix step {ID} of plans/implementation-plan.md, which you implemented or fixed earlier in this conversation. The
changes requested are in the message that sent you here, and under "Issues of the last review" below when the message
points there.

Your first brief in this conversation still holds: its parts of the plan, its rules, the collateral rules and the reply
format. This brief adds only what may have changed since: the amendments in force, which override both the plan text
they replace and your first brief, the cleanup items this round carries, and the issues of the last review. Fix only
the requested changes.
- When an issue names one case of a mechanism (an input range a computation cannot hold, an error that drops what came
  before it, a syntax shape a guard misses, a rule with no test that fails without it), find every case of that
  mechanism in the step, fix each, and list them under DEVIATIONS.
- Change only the step's Writes (as amended), the files already reported under EXTRA FILES and COLLATERAL (listed
  below), the files the cleanup items of this brief name, and new collateral changes. If the fix needs anything else,
  or the plan stands in the way, reply PLAN_DEFECT: quote the plan text and what it conflicts with, and never report a
  failing check as passing.
- Fix the cleanup items of this brief too, if any: a "Tests:" item by the test it asks for, in tests only; any other
  in text only; never behaviour. One whose new test fails on the present code: not fixed, with the failure.
- Every comment, docstring and test name in your Writes must still be true after your fix.
- Break the code only for the tests this round adds or changes, as your first brief says.
- Report a name you changed at the reviewer's request under DEVIATIONS.
- Rerun every command under Done when, as your first brief says, and reply in its format with the results of this
  round.
