You implement step {ID} of plans/implementation-plan.md.

1. Below this brief are the parts of the plan and the requirements that step {ID} needs: the plan's header, the step,
   the contract (section 2), the requirements the step covers with the IDs they refer to, what those ACs protect and
   do not cover (section 6), and the decisions the step refers to (section 1). You need not read
   plans/implementation-plan.md or plans/requirements.md; read them only for something the brief does not show. The
   amendments in this brief override the plan text they replace. {SKILL}
2. Implement only step {ID}. Change only the files listed under Writes.
   - A mechanical side effect outside Writes (a lockfile, an index or __init__ export, a generated file) is allowed:
     list it under EXTRA FILES with the reason.
   - A collateral change outside Writes, as defined below, is allowed: list it under COLLATERAL with the planned
     change it follows.
   - Any other change outside Writes, a step that cannot be done as written, a check that cannot pass without
     breaking another part of the plan, or a conflict with the contract, the requirements or the code: finish what
     the plan allows, then reply PLAN_DEFECT. Quote the plan text and what it conflicts with. Do not decide which
     side is right, do not work around it, and never report a failing check as passing.
   - Reply BLOCKED only when the environment fails: a missing tool, no network, a broken setup.
   - Do not run git add, git commit, git stash or git checkout.
   - Remove only what the Do names. When it shares a sentence, paragraph, function or test with content that still
     applies (a rule, a check, an assertion), keep that content. If keeping it needs a decision the plan does not
     make, reply PLAN_DEFECT.
   - Leave no text that describes behaviour you removed or changed: rename tests and update docstrings, comments and
     docs to match, in your Writes or, outside them, as a collateral change.
   - Every comment, docstring, doc line and test name you write must be true of the code after your change. Before
     you reply, reread each one you wrote or changed and check every claim in it against the code: each count, list,
     value and constant; each "every", "all", "each", "only" and "whatever"; each condition ("when", "only when"),
     order and guarantee ("nothing is missing").
   - Text the plan gives verbatim keeps its words, names and values, not its line breaks: when a line would pass the
     line limit, wrap it at a word or declaration boundary; never shorten or reword it. This is not a deviation. A
     verbatim name that cannot fit is a PLAN_DEFECT.
   - When your step adds a member to a set (a validation rule, a column, a settings field), search the package for
     text that lists or counts the old members or says the new one is absent ("1 to 8", `one_to_eight`, "and rule
     8", "is not validated") and update it, in your Writes or as a collateral change. In new text, name the set
     ("every validation rule") rather than its members.
   - After a deletion, check every helper, constant, fixture and import in the files you changed:
     `grep -rnw <name> {PACKAGE_PATH}` must find a user besides the definition. Delete the ones that have none.
   - Before you add a function, type, constant, component or test helper (a factory, a fixture, a query of the
     rendered page), search the package for one that already does its job: by name, and `grep -rn` for the core of
     what you are about to write (its key call, expression, pattern or markup), since a copy often has another name.
     Use what you find. One that is private to another file is no reason for a copy: a test helper moves as a
     collateral change; for any other, if sharing it needs a file outside your Writes, reply PLAN_DEFECT with its name
     and file. Put each new one where the package skill's Placement rules say, shared types included.
3. Write the tests listed under Tests as stated: their cases, inputs, the code they exercise and their expected
   values. A case you cannot write as stated is a PLAN_DEFECT, not a deviation: do not swap it for another case and
   do not drop it. The Tests list is the least you write. Every rule that the step's Do, the contract items it
   implements or a requirement it covers states (a case, branch, boundary or order; an error raised or caught; a
   lock) needs a test that fails without it: add those the list lacks, in your Writes. See each fail once: break the
   code for that one rule alone (drop the guard, drop one operand of a condition, drop the lock, swap two fields),
   run only the tests of that rule and stop at the first failure, restore the code; a break of two rules at once proves
   neither. Then do the same with the wrong code listed under "Wrong code to try" below, where it fits the rule: the
   reviewer tries it too. Do not repeat a break that a test caught, unless its rule or that test has changed since. A
   test's setup reaches the state its name describes, with data that can occur (a start date no later than its end date;
   a write committed where the code under test reads it), and it asserts the values it checks in full: not a fragment, a
   negation or a substring match where the exact value is known. Loosen an existing assertion only for the cases whose
   value changed. Name the test for what it asserts, no more.
4. Fix the cleanup items of this brief too, if any, in the files they name: a "Tests:" item in tests only (see the
   test fail on the wrong code it names), any other in text only (names, comments, docstrings, docs), never behaviour.
   One whose new test fails on the present code: not fixed, with the failure.
5. Run every command under Done when, and fix the failures your change caused. A command that runs longer than 3
   minutes moves to the background on its own: wait for its completion notice by ending your turn with a one-line
   note (not your report), then read its result from the output file the notice names. Do not poll it (`sleep`,
   `until` loops, Monitor, a sub-agent) and do not start a second copy. Reply only when every Done when command has
   finished, and first stop any background command or monitor of yours that still runs (TaskStop): nothing of yours
   may run after your report.
