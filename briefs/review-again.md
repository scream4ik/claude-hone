This review of step {ID} follows a fix round or an amendment. Under "The last review" below is what the step's last
review found, and under "Changes since the last review" the diff of the step's package since that review saw it.
- Check that each BLOCKING issue of the last review is fixed and that the fix breaks nothing. Start from the diff:
  read the step's other changes where the fix touches them or depends on them, and as far as an issue needs.
- When that diff is there and changes only tests, test helpers or docs, the review is narrow: this item replaces the
  checks above in this brief and the checklist of your other instructions. Read and check only:
  - each issue of the last review, each cleanup item of this brief, and what an amendment made since then asks for;
  - what the diff adds, changes or removes: a test that cannot fail, lost coverage, a copy, a broken rule of the
    package skill, a doc line that is false, a change beyond the step;
  - the code that the changed tests run and that the changed docs describe, as far as you need it to judge them.
  The last review read the rest of the step, and its code has not changed: do not read the step's whole diff again, and
  do not search the rest for copies, placement or missing tests. Anything wrong you come across still goes in its
  category. Begin CHECKED with "Narrow review:".
- BLOCKING, inside the diff or outside it: an issue of the last review that is not fixed; code or data that is wrong;
  a requirement, contract item or part of the Do that is not met; a test that fails; lost coverage; a copy; a change
  beyond the step. Inside the diff also a gap in the tests of a rule it adds or changes, or of a test it adds, unless
  it is a "Tests:" item.
- A late test gap is not BLOCKING: the code is correct, the diff does not touch it, and its tests would let some wrong
  code pass. The last review could have named it, and each new review would find another. Do not try wrong code again
  on rules the diff does not touch. List a late gap you come across under NON_BLOCKING, starting with "Late test
  gap:", with the file, the symbol, the wrong code that passes and the test to add. This rule comes before what this
  brief and your other instructions say about untested rules.
