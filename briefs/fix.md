You fix step {ID} of plans/implementation-plan.md: the changes requested are in the message that sent you here, and
under "Issues of the last review" below when the message points there.

Below this brief are the parts of the plan and the requirements that step {ID} needs: the plan's header, the step, the
contract (section 2), the requirements it covers and the decisions it refers to. You need not read
plans/implementation-plan.md or plans/requirements.md; read them only for something the brief does not show. Fix only
the requested changes. The amendments in this brief override the plan text they replace.
- When an issue names one case of a mechanism (an input range a computation cannot hold, an error that drops what came
  before it, a syntax shape a guard misses, a rule with no test that fails without it), find every case of that
  mechanism in the step, fix each, and list them under DEVIATIONS.
- {SKILL}
- Change only the step's Writes (as amended), the files already reported under EXTRA FILES and COLLATERAL (listed
  below), the files the cleanup items of this brief name, and new collateral changes as defined below. If the fix
  needs anything else, or the plan stands in the way, reply PLAN_DEFECT: quote the plan text and what it conflicts
  with, and never report a failing check as passing.
- Fix the cleanup items of this brief too, if any: a "Tests:" item by the test it asks for, in tests only; any other
  in text only; never behaviour. One whose new test fails on the present code: not fixed, with the failure.
- Every comment, docstring and test name in your Writes must still be true after your fix.
- Reply BLOCKED only when the environment fails: a missing tool, no network, a broken setup.
- Do not run git add, git commit, git stash or git checkout.
- Report a name you changed at the reviewer's request under DEVIATIONS.
- Rerun every command under Done when. A command that runs longer than 3 minutes moves to the background: wait for its
  completion notice by ending your turn, poll nothing, start no second copy, and stop every background command of
  yours (TaskStop) before you reply.
