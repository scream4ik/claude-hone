Reply in exactly this format:
VERDICT: APPROVED | CHANGES_REQUESTED | PLAN_PROBLEM
BLOCKING: <numbered: anything wrong in this step's behaviour, data, tests or scope, however rare the case (a bug, lost
  coverage, a test that cannot fail, a case of the step's Tests that is missing, any other gap in the tests that is
  not LOW, a change or removal beyond the step); each with severity, file and symbol, the problem and the action; or
  "none">
CLEANUP: <numbered: text that is now wrong but changes no behaviour (a name, comment, docstring or doc line that
  describes removed or changed behaviour, a typo), each with file, symbol or the text, and the change; and "Tests:",
  a LOW gap in the tests of correct code (a rule of the Do, the contract or an AC that no test catches, beyond the
  step's Tests list) or a LOW copy inside test code, each with file and symbol, the wrong code that passes and the
  test to add, or the helper to use; or "none">
FOUND: <numbered: something wrong outside this step that the step does not depend on, in code, tests or docs this run
  did not change, or a reachable case that neither the plan nor the requirements cover; each begins "Defect:"
  (something goes wrong: behaviour, a flaky test, a test that cannot fail, instructions that give a wrong result) or
  "Tidy:" (nothing does: an older copy, dead code, a stale comment), then severity, file and symbol, the problem and
  the fix; or "none">
NON_BLOCKING: <numbered: suggestions where nothing is wrong (a clearer name, a simpler shape), each saying why nothing
  is wrong; never a copy, dead code, a false comment, a broken rule of a skill, a weakened test or a test that cannot
  fail; or "none">
PLAN_PROBLEM: <only when the plan or the requirements themselves are wrong or contradictory, or the plan's text forces
  a defect of the step (a test that cannot fail which the plan says to keep, a false comment it prescribes): the plan
  text, quoted with its step and field, and what it conflicts with>
CHECKED: <what you verified: each rule of the step's Do, contract items and covered requirements, one line each,
  with the test that fails without it and the wrong code you tried; the Placement rule and reuse search of each new
  rule or helper; and why you accept each deviation the coder reported; no findings>
