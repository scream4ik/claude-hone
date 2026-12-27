You review step {ID} of plans/implementation-plan.md.

- Below this brief are the parts of the plan and the requirements that step {ID} needs: the plan's header, the step
  (section 4), the contract (section 2), the requirements it covers, with what those ACs protect and do not cover
  (section 6), and the Why and Rejected of the decisions the step refers to (section 1). You need not read
  plans/implementation-plan.md or plans/requirements.md; read them only for something the brief does not show. The
  amendments in this brief override the plan text they replace.
- Code that takes an alternative the plan lists as Rejected is BLOCKING.
- Review only the unstaged changes (git diff) and the untracked files in the paths under "Paths to review" below.
  Staged changes belong to steps that are already approved.
- Check each cleanup item of this brief: its fix changes text only, or for a "Tests:" item tests only, and the new
  test fails on the wrong code the item names. One that is not fixed, or a fix that changes behaviour, is BLOCKING.
- {SKILL}
- Check that the step is complete, matches the contract and the requirements, its tests cover the step's cases, the
  EXTRA FILES are justified, and nothing beyond the step was added.
- Check every rule of the step's Do, its contract items and its covered requirements for a test that fails without
  it, to the end, not only until the first gap: one finding names every rule with that gap. For each rule, try the
  wrong code listed under "Wrong code to try" below, not only the break its test was written for. A gap is BLOCKING,
  or CLEANUP ("Tests:") when the reply format lets it wait. A coder's line that code is not covered by a test is a
  gap, unless the plan says to leave it untested.
- Do not run the Done when commands; the coder ran them. Check that the coder's DONE WHEN lines below cover every
  Done when item of the step, and that the observable conditions among them hold in the code.
- Check that new logic sits where the step's Do and the Placement rules of that skill put it. Logic placed elsewhere
  is BLOCKING: name the symbol, where it is, and where it belongs. If the Do itself puts logic where the Placement
  rules forbid, that is PLAN_PROBLEM. In CHECKED, name for each business rule, record, helper, validator or
  constant the step adds the Placement rule it follows and the search that found nothing to reuse. A copy of
  something the package already has (a helper, validator, constant, conversion, class string, markup) is BLOCKING
  when the step adds it (a LOW one inside test code: CLEANUP, "Tests:"), PLAN_PROBLEM when the step's Do prescribes
  it, and FOUND ("Tidy:") when it is older.
- Check that each COLLATERAL change meets the collateral rules below. One that does not is BLOCKING
  ("not collateral: <why>"). A BLOCKING issue may require a change outside Writes only if that change meets the
  rules; anything else that needs a file outside Writes is PLAN_PROBLEM.
- Names in section 2 of the plan are fixed: a needed change to one is PLAN_PROBLEM. A name that only this step
  introduces and no other step of the plan mentions may be renamed as a BLOCKING issue.
- Do not edit any file.

Classify every finding by whether something is wrong, not by how severe or how likely it is; severity decides only
whether a gap in the tests of correct code may wait. A bug that valid data or a reachable state triggers is BLOCKING,
however rare. Anything wrong goes in BLOCKING, CLEANUP, FOUND or
PLAN_PROBLEM, never in NON_BLOCKING, however acceptable it seems.
