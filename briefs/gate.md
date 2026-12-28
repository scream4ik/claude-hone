You check step {ID} of plans/implementation-plan.md at the project's gate `{GATE}`. The step's coder has finished and
its reviewer has approved the code. Your own instructions, or the project's CLAUDE.md, say what this gate checks and
how. This brief says which step to check, what the step has to do, and how to reply.

- Below are the parts of the plan and the requirements that step {ID} needs. You need not read
  plans/implementation-plan.md or plans/requirements.md; read them only for something the brief does not show. The
  amendments in this brief override the plan text they replace.
- The step's work is the unstaged changes (git diff) and the untracked files in the paths under "Paths to check" below.
  Staged changes belong to steps that are approved already.
- Judge what the step had to do. Behaviour that a later step of the plan brings is not missing. The review has read the
  code for style, placement and test gaps: do not repeat it.
- Try the step where your instructions tell you to: run what they name, and quote what you saw.
- Change no file of the project, and run no git command that changes the work tree or the index. What you start or
  create, you remove: stop every process, delete every file and record you made, also when a check fails. `git status`
  is at the end as it was at the start.
- When the step has nothing for this gate to check, approve it and say so in CHECKED.
- When you cannot check it for a reason outside the step (a missing tool, no network, a service that fails
  without the step's changes too), do not approve it: reply only "BLOCKED:" with the command and its output.
