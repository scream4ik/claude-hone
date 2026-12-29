# The skill of a package

A package's skill, `.claude/skills/<name>/SKILL.md`, holds the rules of its code. The architect plans by it, the coder
writes by it, the reviewer blocks what breaks it, and `/hone:audit` looks for old code that does. So a wrong rule costs
more than a missing one: every run repeats it. `/hone:init` drafts the skill of a package that has none, by this file.

## Read first

Read before you ask: the manifest, the configuration of linters, types and tests, CLAUDE.md and the README, the folders,
and a few typical files of each kind with their tests. Prefer files that changed lately (`git log --name-only`) to old
ones. Look for:

- the kinds of code (screens, handlers, business rules, storage, calls to other systems), the folder of each, and which
  kind imports which;
- what is done in two ways or in two places;
- how errors, input checks and settings are handled;
- where the tests lie, what they replace with fakes, which helpers they share.

## Ask

Ask at most four questions per package, in one go, and only what the code cannot tell and what would change a rule.
Give each its options, with the files that raised it. The user may skip any; a skipped question gives no rule. Such as:

- `a.ts` and `b.ts` do the same thing in two ways: which one is right for new code?
- Which code is old, so that nobody copies it?
- Where would a mistake cost the most?
- Do migrations have to be reversible?

A package with no code yet has nothing to read. Ask what it will be, its stack, its layers and where the business rules
go. Write down the answers and nothing else: no folder, library or convention that the user did not name.

## Write

```markdown
---
name: <name>
description: Rules of the <package> package (<path>) - where code goes, conventions, tests. Use when planning, writing or reviewing code in <path>.
---

# <Package>

<One or two sentences: what it is, its stack.>

## Placement rules

- <a kind of logic> → <its folder or module>, <what may call it, what it may not import>. Example: `<file>`.

## Conventions

- <A rule to follow>. Example: `<file>`.

## Do not copy

- `<file or folder>`: <why it is old, and what to do instead>.

## Tests

- <Where they lie, what each kind covers, the shared helpers, what is replaced with a fake>.
```

- **Every rule comes from the code or from the user.** What the code does is not yet a rule: mark each line you took
  from the code alone with "(from the code)" in the draft you show. The user keeps, corrects or deletes it, and the
  file is written without the marks.
- **No general advice** about a language or a framework: the agents know it, and each line of it weakens the rules that
  matter. "Handle errors" is advice; "a failed request ends in `toUserMessage`" is a rule.
- **Every file and symbol you name exists**: check each before you show the draft.
- **Leave out** a section with nothing to say, what a linter or the type checker already enforces, the check commands
  (`.claude/hone.json` has them), and a list of the files: the code is the inventory.
- At most 600 words. Placement rules first: they are what a coder cannot guess.
