Step {ID} is an extra step: it fixes what the run found, and its text was written without reading the code. For it,
three rules differ from the rest of this brief:

- Its Writes are where the fix starts. Another file of the same package may change when the fix or its test needs it:
  the file where the code belongs, a caller, a test that asserts the old behaviour the Do changes. Each is listed under
  EXTRA FILES with the reason. The step still does only what its Do and the next rule ask.
- When the Do fixes a defect, the same mistake elsewhere in the package belongs to the step: `grep` for the expression,
  the call or the missing guard at fault, fix each place with its test, and name them under DEVIATIONS. Only report
  there a place where the right behaviour is not plain, any other defect, and, when the places fill more than ten files
  beyond the Writes, all that the Do does not name. A reviewer lists a place the step missed under FOUND, not BLOCKING.
- A Done when line that no correct fix can pass, because of work another step staged, older code the Do leaves alone or
  a path git ignores, is reported as `not applicable: <why>`, with the narrower check that was run instead. A failing
  test, type check, lint or build is never that.

What stays a plan defect: a Do that conflicts with the contract, the requirements, a project rule or itself, and a fix
that needs another package.
