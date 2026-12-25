# The overview for the team: `plans/overview.md`

`/hone:architect` reads this when `overview` in `hone config` is `on`, and `/hone:development` at its finish, for the
last section. The overview tells the developers of the project what the run will do, before it starts. A reader who
knows the product but has read neither the requirements nor the plan can say afterwards how the feature will work,
what will be new in the code, and what they would object to.

## Rules

- **Explain, do not list.** "A table keeps the results" says that something exists; say what puts a row there, who
  reads it and what happens next. A sentence that a reader could answer with "and what does that mean?" is not
  finished.
- **Show the real shapes**, copied from the plan's contract, for the one or two that carry the feature: a request with
  its response, the columns of a new table, the states of a screen. Say of the others what they are for.
- **Plain English.** One idea per sentence. Explain a term of the domain or of the project where it first appears,
  unless every developer of the project uses it daily.
- **No ids of the pipeline** (steps, REQ-, AC-, D-, P-, AM-, F-), no Writes, Done when, commands or grep patterns, no
  line numbers. Name code by module, class or function, and only where the reader would look it up.
- **Every fact about the run is in the plan or the requirements;** what happens today may come from the code. The
  overview decides nothing the plan does not, and invents no reason, cost or rejected alternative that nobody recorded.
  Where the story has a gap, the plan has one: fix the plan first.
- **Tell each fact once,** where the reader needs it first: behaviour under How it will work, and under Not included
  only what appears nowhere above. Two sections may name again, in a few words, what the story told: Decisions, to
  give the reason, and Effects outside the code, whose list is complete.
- **Length follows the task:** about 400 words for a fix, at most 1,500 for a large feature, without the diagram, the
  code blocks and the tables. To get there, drop the details that change nothing for the reader, not the failure case or
  the example. Cut a section with nothing to say, except Effects outside the code.

## Format

```markdown
# <feature>: what this run will do

## In short
<3–5 sentences: what happens today and why that is a problem; what will happen after the run, and for whom; what is
still missing after it. The source: the requirements or the Fast Track task>

## How it will work
<the main case from its trigger to its last effect, as numbered steps: who or what acts, what the system does, what is
stored, what the user sees. Then the other outcomes, each in a line or two: refused, failed, repeated, already done.
One such story per flow. When three or more parts talk to each other (screens, services, jobs, outside systems), a
Mermaid sequence diagram of the main case. For a refactoring or a removal: how it works before, and after>

## What changes in the code
<per affected package, under its own heading: what is new, what changes, what goes away, and what each new part is
for. With it, the one or two shapes that carry the feature: a request with its response, a table's columns with what
each holds, a screen's states, or the signature that other modules will call>

## The work, in order
<at most about 8 lines, each a step of the plan or a group of them, in the order they run: what exists after it that
did not before. Say which parts run side by side>

## Decisions you may want to question
<at most 6, the ones hardest to undo first: the question, the choice and its reason, and, where the plan records them,
what it costs and the alternative that lost. A stored format or a public interface counts as hard to undo; a name or
a file's place does not>

## Not included
<what a reader might expect and will not get, with the reason or the later task; the known limits it leaves, each with
the case in which someone notices it>

## Effects outside the code
<migrations; changes to an API, a stored format or a configuration that others read, and what they must do and when;
new dependencies; steps that run against a database or a service, or send messages; or "none">

## How to check it
<what the team tries by hand after the run: the action and the result to expect; what to watch after the merge>
```

## After the run

`/hone:development` appends one section at its finish. Its rules are the same: a reader who knows the overview, and
nothing of the run, understands it. `hone finish` refuses to archive a run whose overview lacks the section, or whose
section names an id of the pipeline.

```markdown
## What changed against the plan
<what works differently from the text above, and why: each amendment and added step that changes behaviour, a shape or
a decision, by what it changes. In one line, how many only corrected the plan's checks, tests or wording>
<the decisions the user made during the run>
<problems outside the task: the ones fixed; then the ones left, each with the case in which someone notices it and the
reason. In one line, how many were only tidying>
```

When nothing differs: "Nothing: the run followed the plan."
