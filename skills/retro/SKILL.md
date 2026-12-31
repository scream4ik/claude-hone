---
name: retro
description: Review archived /hone:development runs and the latest audit, find recurring defects of the pipeline (architect, coders, reviewers, arbiter, orchestrator, package skills) and propose small, evidenced changes to their files, the plugin's or the project's, for the user to approve, removals of redundant rules included. Proposes only; applies nothing without approval.
disable-model-invocation: true
allowed-tools:
  - Bash(hone *)
  - Read(~/.hone/*/hone-audit/**)
  - Read(~/*-hone-audit/**)
---

# Pipeline retrospective

The `/hone:development` pipeline archives every run. Every run leaves evidence of what the pipeline got wrong: each
amendment is a defect of the plan, each BLOCKING finding a defect of a coder, each false PLAN_DEFECT a coder misreading
the plan, each stop a gap in the orchestrator or the arbiter. The audit (`/hone:audit`) adds what the runs cannot
show: problems that every review passed and that now sit in the merged code. You turn that evidence into proposals for
the prompt files, and the user decides which ones to apply.

Every rule added makes each other rule weigh less. So you look for text to remove as hard as for text to add, and you
measure what the runs cost as well as what they got wrong.

Apart from your notes and the report, you never change a file before the user approves the proposal that changes it. You never touch application code,
and you never change requirements or plans of past runs, or the audit. Run no tests, type checks, linters or builds.

Run shell commands the way the project's CLAUDE.md requires.

If the project has `.claude/hone/retro.md`, read it before anything else: it holds the project's additions to these
instructions. Follow them as part of these instructions.

Reach the archive only through the `hone` command (`hone <command>` below): a hook blocks every other tool, and do not
look for its location. Sub-agent transcripts are outside the archive: read them with the Read tool. Run each `hone`
command as a Bash command of its own, with nothing before or after it: the sandbox exclusion that lets it write does
not cover `cd <folder> && hone ...` or `hone ... && ls`.

The audit is the latest `audit-*.md` in the directory that `hone audit-dir` prints. Read it with the Read tool, and
only that one: it carries over everything still open.

The prompt files have two owners:

- the plugin's: `${CLAUDE_PLUGIN_ROOT}/agents/*.md`, `${CLAUDE_PLUGIN_ROOT}/skills/*/SKILL.md` and
  `${CLAUDE_PLUGIN_ROOT}/docs/pipeline.md`. They hold how the pipeline works, in every project;
- the project's: its CLAUDE.md, `.claude/skills/*/SKILL.md` (the package skills among them), `.claude/agents/*.md`,
  and `.claude/hone/<name>.md`, its additions to the plugin's skill or agent of that name. They hold the rules of
  this project's code, and what this project adds to the plugin's rules.

You apply a change to a plugin file only when `${CLAUDE_PLUGIN_ROOT}` is a development checkout: a git working tree
(`git -C ${CLAUDE_PLUGIN_ROOT} rev-parse --show-toplevel` succeeds) outside `~/.claude/plugins`. An installed plugin
is replaced by its next update, so there a proposal to a plugin file is a proposal for the hone repository: you
report it and do not change the plugin's file. When it only adds a rule or refines one, it can also apply in this
project now, as an addition: an entry in `.claude/hone/<name>.md`, named after the plugin's skill or agent
(`architect`, `code-reviewer`), headed by the proposal's id and the retro's date. An addition is a project file, so
an update keeps it. A change that removes or replaces the plugin's text cannot be an addition: next to the text it
contradicts, it would give the agent two opposite rules.

What the user is offered for a proposal for the hone repository depends on `plugin_proposals` in `hone config`. With
`issue` (the default), it is offered as an issue for the user to submit to the hone repository (section 7). With
`off`, it stays in the report, and the user is offered only those that can be an addition, as additions.

## 1. Collect

1. `hone pending` → the runs no retro covers yet.
2. `hone retro` → the previous retro, if any: its applied proposals, its proposals for the hone repository, what it
   left open, the metrics it recorded and its line `Audit covered: <file>, RF-<n>`.
3. The audit, and what is new in it. When no previous retro covered an audit, everything in it is new. When the
   previous retro covered this same file, nothing is. Otherwise new is: the items with an id above that retro's
   RF-<n>, the items with Status `reopened`, and the bugs and Rule questions that retro's report does not mention.
4. If there are no pending runs and nothing new in the audit, say so and stop. If there are fewer than 3 pending
   runs, tell the user that the evidence of the runs is thin and ask whether to continue.
5. `hone summary` → the metrics and the cost of the pending runs, also by task type and by agent, how the
   sub-agents' tool calls went (Tools), what each session cost (Sessions), and the size of the prompt files, the
   plugin's and the project's. Use its numbers; do not recount by hand. Compare a metric only within a task
   type: runs of different types go wrong in different ways, so a change across a mix of types is no evidence. A run with no type: set it with `hone set-type <type> <run>`, by its plan, before you compare.
6. For each pending run, one run at a time: `hone show <run> progress.md` (amendments, cleanup, found items, stops,
   notes) and `hone evidence <run>` (what each coder, reviewer and arbiter reported as wrong, step by step, and the
   tool calls that went wrong). Then append its defects to `plans/retro-notes.md` (section 2) before you read the next
   run: the runs together do not fit in this conversation. Use `hone show <run> events.jsonl` (the whole reports),
   `hone show <run> implementation-plan.md` and a sub-agent's transcript (the `transcript` field of an event) only
   when the evidence alone does not show what happened.

## 2. Build the defect list

Every one of these is a defect. Record each in `plans/retro-notes.md` with its run, step and a short quote, one line
per defect, under a heading for its run; append with a heredoc (`mkdir -p plans` first),
beside the reads of the next run. Add what you verify
in the later sections too: a cause with its file, the mark of a previous proposal with its runs. Write the report from
the notes. `hone save-retro` deletes them.

| Evidence | Defect of |
|----------|-----------|
| An amendment (AM-n) | the plan, so the architect |
| An arbiter AMEND whose CODE CHANGE fixes a coder's misreading, or a PLAN_DEFECT the arbiter found to be no defect | the coder |
| A BLOCKING finding | the coder, or the package skill when the coder followed it |
| A CLEANUP finding | the coder (stale text left behind, or with "Tests:" a small gap in its tests) |
| A NON_BLOCKING item that says something is wrong: false, stale, untested, unable to fail, broken; not a "Late test gap:" of a second or later review, which belongs there | the reviewer (a finding it did not classify) |
| A FOUND item that is a case the plan and the requirements leave out | the architect, or `/hone:requirements` when the case is a product decision |
| A defect found in a later step, the verification step or by the user, that an earlier review passed | the reviewer of the earlier step |
| A step at its fix-round limit, a third arbitration, a stop | the orchestrator or the arbiter, whichever let it get there |
| An ESCALATE the user answered with a rule anyone could have applied | the arbiter's authority or the plan's recorded intent |
| A run without events | the logging setup (tell the user; it is not a prompt defect) |

A FOUND item in code the run did not change is no defect of that run: it is a problem the run came across. When an
agent wrote that code, it counts as a bug in code an agent wrote (From the audit, below, says how to find the writer).
Either way, list it in the report's Found section. One that 2 or more runs found is a task for the user to consider.

The Tools section of `hone summary` adds evidence that no report states. Each sub-agent that shows it is one
occurrence; `hone evidence <run>` names the step and the commands:

| Tool evidence | Defect of |
|---------------|-----------|
| Polls, or a command Claude Code `blocked` | that agent's file: how it waits for a long command |
| A `missing tool` | the agent's `tools:` list, or the instructions that name the tool |
| A failing command that one agent repeats 3 or more times | the coder, or the plan's Done when when the command itself is wrong |
| `permission denied` | the project's permission settings (tell the user; it is not a prompt defect) |
| Development's sub-agents not in events (Sessions) | the development skill: the orchestrator launched them outside its message templates |

### From the audit

An audit item or bug is a problem in the merged code. It is a defect of the pipeline only when an agent wrote the
code: a bug always, an item when a rule against it existed or when no rule would stop an agent from writing it again.
For each new item and bug, take the Origin of its places (commit, `agent` or `human`, pull request and branch); for
an item, also the date of the rule it names: `git log -S '<a phrase of the rule>' --format='%h %ad' --date=short --
<file of the rule>`, the last line. Record each defect with the audit date, its RF id, bug or Rule question, and the
place:

| Audit evidence | Defect of |
|----------------|-----------|
| A place a human wrote, or an item's place an agent wrote before the rule it breaks existed | nobody: not a pipeline defect. The refactoring or the fix removes it |
| A bug in code an agent wrote | the reviewer that passed it, and the coder or the plan whose tests miss its case, as for a defect found by the user |
| An item's place an agent wrote after the rule it breaks existed | the reviewer of its package that passed it and the coder that wrote it (ignored rule); the architect when the run's plan put the code there |
| An item whose Rule is "judgement", with a place an agent wrote | the package skill, or CLAUDE.md for a package without one (missing rule) |
| A Rule question | the file it names: missing rule, wrong rule or contradiction, as its kind says. A missing guard is a check for the user's next task (a lint or architecture rule), which the skill then names, not a prompt change |
| An item with Status `reopened` | as the rows above, by the Origin of the code that brought it back; if its refactoring added a Guard that did not catch it, tell the user: the Guard is code, not a prompt |

The agents of a package are its `coder` and `reviewer` in `hone config`. To tell whether the plan or the coder put
the code there, find the run: `hone runs --branch <branch of the Origin>`, then `hone show <run>
implementation-plan.md`. A branch without an archived run predates the archive: the defect is the package's coder and
reviewer.

## 3. Find the cause

Group the defects by cause, not by symptom. For each group:

1. **Locate the file that should have prevented it, and its owner** (see above). An agent's file is
   `${CLAUDE_PLUGIN_ROOT}/agents/<agent>.md` for `hone:<agent>` and `.claude/agents/<agent>.md` for a project agent;
   a package's skill is the one `hone config` names. A rule about this project's code, layers, domain or commands goes
   to a project file, even when a plugin agent broke it.
2. **Decide which of two kinds it is.** A missing rule: nothing in that file covers the case → add a rule. An
   ignored rule: the file covers it, the agent did not apply it → do not repeat the rule louder. Make it checkable
   instead: a line in a self-check, a field in a reply format, a check in the reviewer's list, a command in Done
   when. When an audit item's Guard already makes its case mechanical, the item is the fix: point to it instead of
   proposing a prompt change.
3. **Search every pipeline file for rules about the same thing** (grep the plugin's agents, skills and
   `docs/pipeline.md`, and the project's CLAUDE.md, skills, agents and additions in `.claude/hone/`). The change must not contradict any of them;
   if it would, the proposal changes both sides. A rule the new one makes redundant is removed in the same proposal.
4. **Look up what was tried.** `hone retro --history` prints what every retro proposed, for which problem, and how the
   next one judged it. Count the applied prompt changes made for this cause: the cause, not a wide class such as
   "tests". When two or more did not end the defect, another wording will not either: the proposal is no prompt text
   for an agent, and its Evidence names those attempts by date and id. It is one of these:
   - a check in code that fails on the defect: a lint rule, a test, a script in Done when (a task for the user, so it
     goes in the Open list too), or a hook or a `hone check-plan` item (for the hone repository);
   - a change of the process: another agent does it, or at another point;
   - accepting the defect, with what it costs per run and why that is less than the cure.

   The same proposal removes the text of the attempts that were marked **did not work**.

A group becomes a proposal only when it has **at least 2 occurrences across the pending runs**, or 1 occurrence of a
defect that reached the user or the merged code; every audit defect has. One incident is a story, not a pattern: list
it under "Watch" and check it again in the next retro.

## 4. Check the previous proposals

For every proposal applied in the previous retros, take the runs made at or after its commit, by the owner of its
file: `prompts_version` for a project file, the `+<sha>` of `plugin_version` for a plugin file (its commit is in
`git -C ${CLAUDE_PLUGIN_ROOT} log`), both in `hone show <run> run.json`. When `plugin_version` names several versions,
each must hold the commit (`unknown` does not). Leave out runs whose prompts were dirty (`prompts_dirty`) or whose
plugin was (a version ending in `-dirty`). Of those, count the runs that reached its case: a step of the kind where
its defect occurred (a step in a given package, a step that deletes tests, a plan with a migration). Then mark it:

- **worked**: at least 3 runs reached its case, and its defect class recurred in none;
- **reduced**: at least 3 runs reached its case, and its defect class recurred, but per run that reached its case at
  least a quarter less often than in the runs that reached it before its commit. Give both rates. Keep its text: what
  still recurs gets a proposal added to it, never one that replaces or removes it;
- **did not work**: its defect class recurred in a run that reached its case, and not a quarter less often than
  before. Propose something different, never the same rule again, and remove its text in that proposal;
- **not yet tested**: fewer than 3 runs reached its case. Say how many did.

Before you mark one **worked** or **reduced**, compare the models of the agent its file instructs in the runs before its commit and
in those after: `hone summary` of each set, its "Models by agent" table for a sub-agent and its Sessions table for
requirements, architect or the orchestrator. If that agent ran on a model after the commit that it did not run on
before, the better result may be the model's. Judge the proposal by the runs on the new model alone, by the same
counts, and in place of **worked** or **reduced** mark it **holds**, naming the models before and after: the rule or
the model ended the defect, and the runs cannot tell which. Its text stays, and later retros need not check it again.

A proposal for the hone repository is **not applied** while neither the plugin's file nor an addition holds its
change. Applied as an addition, it is judged as a project file, by `prompts_version`. Once the plugin's file holds
the change, judge it as above by the runs on the versions of hone that hold it, which `hone runs --holding <file>`
lists (`agents/coder.md`; on stdin, `<<'EOF'`, a sentence of the change as the file has it). Name the first of them.

Proposals applied in one commit share their runs: when their defect classes overlap, judge them together and say so.
A proposal made from audit evidence is also tested by the audit: does a new item or bug of its class have a place an
agent wrote after the proposal's commit?

**What the previous retro left open** is its Open list and every proposal of it that got no decision; for a report
without that list, also the tasks it leaves to the user (a check to build, a setting, a fix in code). Look for each in
the code and the prompt files, not only in the report: what is done, or what the user rejected, is dropped. A proposal
whose defect came back in these runs is proposed again (section 6). The rest goes in this report's Open list, with the
date of the retro that raised it.

## 5. Find rules to remove

Look for text to remove in the files that this retro's defects point to, and in every file that grew since the
previous retro (the prompt sizes in `hone summary`, against the previous retro's Metrics):

- a rule that a mechanical check now enforces: an architecture check (such as an import contract), a lint rule, a
  test, a script, a command in Done when. The check stays; the prose that repeats it goes;
- a rule stated twice, in one file or in two (a project file that repeats a pipeline rule of the plugin included): it
  stays where the agent that applies it reads it;
- a rule that a later rule replaced or contradicts, or whose case no longer exists in the code;
- the text of a proposal marked **did not work** (section 4);
- an entry of `.claude/hone/` whose change the plugin's file now holds: the update brought it, and the entry only
  repeats it.

A rule that never fired is not a candidate on that ground alone: the defect it prevents may simply not happen any
more. A removal is a proposal like the others (section 6); its Evidence quotes the check, the other rule or the
commit that makes the text redundant. A removal that touches a protected rule goes under "Weakens a safeguard".

Aim for a retro whose applied proposals together add no words. When they add more than they remove, the report says
how many and why they are worth it.

## 6. Write the proposals

Each proposal:

- **Problem:** the defect class, in one sentence; for a removal, why the text is redundant.
- **Evidence:** run, step, and a quote of at most two lines, for each occurrence; for the audit, its date, the RF
  id, bug or Rule question, and the place with its Origin.
- **Cause:** the file and its owner (plugin or project), and missing rule or ignored rule; for a removal, redundant.
- **Change:** the exact text to add, replace or remove, with its file and section, small enough to review in a
  minute; for a check in code, what it reads, what it fails on and where it runs. Prefer a line in an existing list or self-check over a new section, and replacing a rule over adding one.
- **Words:** +<added> / −<removed>.
- **Expected effect:** what should stop happening, and which metric of `hone summary` should move or which kind of
  audit item should stop appearing.
- **Risk:** what could get worse (more fix rounds, more escalations, more minutes or tokens per step).

### Protected rules

These rules guard the pipeline against passing work that is wrong. A proposal that removes, weakens or narrows one
of them goes in its own section, "Weakens a safeguard", with its evidence. Never merge it into another proposal:

- a check is replaced, never removed or weakened until it always passes (the arbiter's STILL CATCHES);
- a coder never reports a failing check as passing, and never works around the plan;
- a rare but reachable bug is a defect ("rare is not impossible"); classification by "is it wrong", not by severity,
  which decides only that a LOW gap in the tests of correct code waits for its package's last step ("Tests:");
- deleted tests keep their assertions about behaviour that still exists;
- placement rules come before minimal change;
- the user owns WHAT: requirements, acceptance criteria, DECIDED decisions, the contract;
- the architect, the reviewers and the arbiter run no tests;
- the loop guard (third arbitration) and the fix-round limit stop a step that goes round in circles.

"Reviewers block too often" or "too many fix rounds" is never by itself a reason to weaken a safeguard: first check
whether the findings were right. Right findings mean the coder or the plan needs the fix.

## 7. Report and apply

Write the report with the Write tool to `plans/retro-<YYYY-MM-DD>.md`, then store it with
`hone save-retro plans/retro-<YYYY-MM-DD>.md`, which moves it into the archive:

```markdown
# Retro <YYYY-MM-DD>

Runs covered: <run_id>, <run_id>, … | none
Audit covered: <audit file>, RF-<highest id it mentions> | none

## Metrics
<the summary tables (runs, by task type, cost, by agent, prompt size), and the change against the previous retro
within each task type>

## Audit
<each new item, bug and Rule question: the defect it counts as and its file, or why it is not a pipeline defect>

## Found
<each FOUND item in code the runs did not change: file, problem, the runs that found it; those that 2 or more runs
found first>

## Previous proposals
<P-id: worked | reduced | holds | did not work | not yet tested | not applied, with the runs that reached its case and the evidence>

## Proposals
<R-1, R-2, … as in section 6, removals included; a plugin file's proposal outside a development checkout marked
"for the hone repository", and "can be an addition" when it only adds a rule or refines one>

## Issues for the hone repository
<only with plugin_proposals `issue`: each issue the user chose to submit, its text and the link `hone issue-url`
printed>

## Weakens a safeguard
<only if any>

## Open
<O-1, O-2, …: each task for the user that this retro raises, and each item an earlier one left open: what is to be
done, where, and the date of the retro that raised it>

## Watch
<single incidents to check next time>
```

`Audit covered:` names the latest audit and its highest RF id even when nothing in it was new; `none` only when there
is no audit yet. `save-retro` refuses a report without the two `covered:` lines: keep their format exactly.

Then show the user a short list: each proposal's id, its file and owner, its words and its problem in one line, with
"for the hone repository" and "can be an addition" where they apply, plus the metrics that changed most. With
`plugin_proposals` `off`, leave out the proposals for the hone repository that cannot be an addition. Ask which ones
to apply, which proposals for the hone repository to submit as an issue (only with `issue`), and in the same question
whether the user wants the report as a web page (see the end of this section). List the Open items too, and for each
that an earlier retro raised, Rule questions aside, ask for one word: now, later or never. Apply exactly the approved
ones; when the user approves a proposal for the hone repository as an addition, write it to `.claude/hone/<name>.md`.

A Rule question of kind missing, wrong or contradicts needs the user's decision, and "later" only brings it back in the
next audit. When the audit has some that no proposal settles, old ones included, ask in that first question too
whether to settle them now, and recommend it. Then ask them one at a time: what the code does today (read it), the
possible rules, and the one you recommend, with why and its text for the skill. That both ways are fine is a rule too:
written down, it ends the question. The answer approves the text: apply it like a proposal, with an Open item for code
that breaks it. What the user leaves unanswered stays open.

For each proposal the user chose to submit, write the issue and run `hone issue-url` with it on stdin
(`hone issue-url <<'EOF'` … `EOF`): a first line `# <title>`, the defect in hone's terms, then **Problem:**,
**Evidence:**, **Change:**, **Expected effect:** and **Risk:**, each on its own line. The issue is public, so it names
nothing of this project: no project, package or file names, paths, symbols, code, quotes from its files or reports,
run ids or dates. Its evidence is the defect in general terms and counts ("3 of 5 runs, caught in review"); its change
is the exact text for the plugin's file. Give the user the link it prints: they open it, read the issue and submit it
themselves. Never submit it yourself. When you offer issues, add that `"plugin_proposals": "off"` in
`.claude/hone.json` stops these offers.

Then add to the report which were applied, applied as an addition, offered as an issue, rejected or deferred, with the
user's reason when they gave one, and the net words of the applied ones. Bring the Open list up to date: a deferred
proposal joins it, a `never` leaves it for good, and a task to do now stays until it is done: give the user the
`/hone:requirements` command for it. Store the report again the same way: `save-retro` replaces the report of that
date. Tell the user to commit the changed files on their own: the project's prompt files, additions included, in the
project and, for a development checkout, the plugin's files in its repository (`${CLAUDE_PLUGIN_ROOT}`), after
`${CLAUDE_PLUGIN_ROOT}/evals/run.sh` shows that the changed plugin files still do what its cases check. Each commit is
the version that the next retro measures against.

When the user wants the web page, make it after the report is stored for the last time, so that it shows what was
applied: `hone retro-page` writes the stored report as an HTML page outside the repository and prints its path; give
the user that path. If this session has a tool that publishes Claude artifacts, the question also offers to publish
the page there, as a private artifact that only the user can open until they share it. Publish it only when the
user says so, as the file `hone retro-page` wrote, and give the user its link.
