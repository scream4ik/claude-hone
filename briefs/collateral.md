A collateral change is a change outside the step's Writes. It is allowed only when all of these hold:
a) it is in the same package as the step;
b) it only follows through a change this step makes as the plan says: a symbol renamed, moved, re-signed or
   removed -> imports, names, call shapes, fakes of a changed protocol, fixtures that build a changed model; a
   comment, docstring, doc line or test name that the change makes false -> reworded to describe the code after it;
c) it changes no production behaviour and no test assertion, except to a value that the plan or the requirements
   state verbatim;
d) it touches nothing in the plan's section 2 (Contract).
Deleting a test is never collateral. Rule c is the guard: never change what a test checks to make it pass.
