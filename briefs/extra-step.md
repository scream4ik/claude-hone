Step {ID} is an extra step: it fixes what the run found, and its text was written without reading the code. For it, two
rules differ from the rest of this brief:

- Its Writes are where the fix starts. Another file of the same package may change when the fix or its test needs it:
  the file where the code belongs, a caller, a test that asserts the old behaviour the Do changes. Each is listed under
  EXTRA FILES with the reason. The step still does only what its Do asks.
- A Done when line that no correct fix can pass, because of work another step staged, older code the Do leaves alone or
  a path git ignores, is reported as `not applicable: <why>`, with the narrower check that was run instead. A failing
  test, type check, lint or build is never that.

What stays a plan defect: a Do that conflicts with the contract, the requirements, a project rule or itself, and a fix
that needs another package.
