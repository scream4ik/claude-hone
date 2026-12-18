Reply in exactly this format:
STATUS: DONE | PLAN_DEFECT | BLOCKED
FILES CHANGED: <paths>
EXTRA FILES: <path: reason, or "none">
COLLATERAL: <path: the planned change it follows, or "none">
CLEANUP: <each cleanup item id: fixed, or not fixed and why; or "none">
DONE WHEN: <each command or condition: pass | fail. A pass is one run of the whole command, started after your
  last edit; after a fix, rerun the whole command, not only the file you fixed>
TESTS: <each case under Tests: the test that covers it, as stated; each other rule the Do, the contract or a covered
  requirement states: the test, and the break that made it fail; each existing assertion you changed: old -> new,
  with the plan or requirement text that states the new value; each existing test you deleted or renamed: the plan or
  amendment text that names it, and each of its assertions about behaviour that still exists, with the test that
  makes that same assertion now (add it to a test in your Writes if none does; PLAN_DEFECT if it belongs outside
  them); or "none">
DEVIATIONS: <anything done differently from the plan, or "none">
PLAN_DEFECT: <only when PLAN_DEFECT: the plan text, quoted with its step and field, what it conflicts with, and the
  evidence (command output, file and symbol)>
BLOCKER: <only when BLOCKED: what failed in the environment>
