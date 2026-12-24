This review of step {ID} follows a fix round or an amendment. Under "The last review" below is what the step's last
review found, and under "Changes since the last review" the diff of the step's package since that review saw it.
- Check that each BLOCKING issue of the last review is fixed and that the fix breaks nothing. Start from the diff:
  read the step's other changes where the fix touches them or depends on them, and as far as an issue needs.
- BLOCKING, inside the diff or outside it: an issue of the last review that is not fixed; code or data that is wrong;
  a requirement, contract item or part of the Do that is not met; a test that fails; lost coverage; a copy; a change
  beyond the step. Inside the diff also a rule it adds or changes, or a test it adds, with a gap in the tests.
- A late test gap is not BLOCKING: the code is correct, the diff does not touch it, and its tests would let some wrong
  code pass. The last review could have named it, and each new review would find another. Do not try wrong code again
  on rules the diff does not touch. List a late gap you come across under NON_BLOCKING, starting with "Late test
  gap:", with the file, the symbol, the wrong code that passes and the test to add. This rule comes before what this
  brief and your other instructions say about untested rules.
