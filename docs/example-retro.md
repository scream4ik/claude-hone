> An example: the first retro of a real project, as `/hone:retro` wrote it. The project's name, run names, pull
> requests and commits are replaced or removed, and so are the details of the bugs it found. The numbers, evidence
> and proposals are the retro's own.

# Retro 2026-12-02

Runs covered: 2026-12-01-0330-feature-1, 2026-12-01-1316-refactor-1, 2026-12-01-1803-feature-2, 2026-12-01-2134-removal-1, 2026-12-02-0723-feature-3, 2026-12-02-1000-refactor-2
Audit covered: audit-2026-12-02.md, RF-016

This is the first retro after the switch to hone. Runs 1 to 3 ran on the project's own pipeline, and runs 4 to 6 on
hone 0.1.0. Hone 0.3.0 is installed now, and no run has used it yet.

## Metrics

### Runs

| # | Run | Type | Pipeline | Steps | Fix rounds | Reviews | Blocking | Cleanup | Plan defects | Arbitrations | Escalations | Amendments | Stops | Agent min | Output k |
|---|-----|------|----------|-------|------------|---------|----------|---------|--------------|--------------|-------------|------------|-------|-----------|----------|
| 1 | 2026-12-01-0330-feature-1 | feature | own pipeline | 14 | 0 | 16 | 1 | 3 | 0 | 2 | 0 | 2 | 1 | 302 | 1577 |
| 2 | 2026-12-01-1316-refactor-1 | refactor | own pipeline | 2 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 13 | 30 |
| 3 | 2026-12-01-1803-feature-2 | feature | own pipeline | 15 | 5 | 22 | 12 | 5 | 1 | 3 | 0 | 3 | 0 | 179 | 1148 |
| 4 | 2026-12-01-2134-removal-1 | removal | hone 0.1.0 | 4 | 1 | 6 | 2 | 1 | 1 | 2 | 1 | 3 | 2 | 65 | 184 |
| 5 | 2026-12-02-0723-feature-3 | feature | hone 0.1.0 | 10 | 7 | 26 | 12 | 7 | 2 | 11 | 2 | 8 | 3 | 144 | 943 |
| 6 | 2026-12-02-1000-refactor-2 | refactor | hone 0.1.0 | 10 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 40 | 214 |

Runs 1, 2 and 6 had no fix round and no amendment. Run 1's one stop was the environment: an uncommitted change to
the engine skill at the start.

How far to trust these numbers:

- **Run 5 is undercounted.** 18 of its sub-agents are not in `events.jsonl`. All 18 came after the orchestrator's
  context was compacted, at about 07:03 UTC. From then on its messages no longer followed the message templates, so
  the logging hook did not match them. The 18 are one arbitration that recorded a user decision, the arbiters of the
  verification defects and of the pre-commit round, the coders of reopened steps (9 of them in the pre-commit round),
  and 2 reviewers ("Re-review", "Final review"). Run 5's real blocking, fix-round and review counts are higher.
- **Polls.** Run 5 shows 3 polls and run 6 shows 3. The real ones were short waits for the dev server (`sleep 3`,
  `sleep 5`). The rest are Python `while` loops in heredocs, which the metric counts as polls.

### By task type, against the runs of retro 2026-11-30

| Type | Runs / steps (11-30 → 12-02) | Fix rounds/step | Blocking/review | Cleanup/review | Plan defects/step | Amendments/step | Output k/step |
|------|------------------------------|-----------------|-----------------|----------------|-------------------|-----------------|---------------|
| feature | 2 / 14 → 3 / 39 | 0.29 → 0.31 | 0.28 → **0.39** | 0.44 → **0.23** | 0.21 → **0.08** | 0.43 → 0.33 | 80 → 94 |
| refactor | 2 / 11 → 2 / 12 | 0.00 → 0.00 | 0.07 → 0.00 | 0.29 → 0.00 | 0.09 → 0.00 | 0.36 → 0.00 | 87 → **20** |
| removal | 2 / 9 → 1 / 4 | 0.44 → 0.25 | 0.31 → 0.33 | 0.08 → 0.17 | 0.11 → 0.25 | 0.11 → **0.75** | 35 → 46 |

What moved:

- **Feature runs block more, on tests.** Of the 27 BLOCKING items across all runs, 16 say a test is missing or cannot
  fail (runs 1, 3 and 5). 9 of the 13 fix rounds carry at least one such item (R-1).
- **Feature cleanup halved**, from 0.44 to 0.23 per review.
- **Fewer plan defects in features, but the ones left are expensive.** There were 3 escalations: run 4 AM-2 and run 5
  AM-2 and AM-4. All three are contract errors (R-2, S-1).
- **Refactors were clean**, and they cost a quarter of the output per step.
- **The one removal run had 3 amendments in 1 step.** Each one added text outside Writes that the removal made false.
  The third arbitration stopped the step (R-9).

### Cost and tools

- Agent minutes 743, output 4,096k tokens. Run 1 alone is 302 minutes and 1,577k.
- Run 5: 52 sub-agents, 1,653 tool calls, 20 failed. 1 failure was a missing tool: a coder called `bash` instead of
  `Bash`.
- Run 4's slowest command was the full engine suite, at 183 s with `pytest -n 4`. At the last retro it took 849 to
  869 s.

### By agent

| Agent | Steps | Fix rounds/step | Blocking/review | Cleanup/review | Plan defects | Arbitrations | Min/step |
|-------|-------|-----------------|-----------------|----------------|--------------|--------------|----------|
| coder-app (own pipeline, run 3 api and dashboard) | 12 | 0.42 | 0.63 | 0.26 | 0 | 2 | 11.9 |
| coder-engine | 23 | 0.04 | 0.11 | 0.15 | 2 | 5 | 18.1 |
| hone:coder | 20 | 0.35 | 0.33 | 0.19 | 2 | 11 | 9.2 |

### Prompt size (baseline)

`hone summary` counts 47,525 words.

- Plugin (hone 0.3.0): development 4899, requirements 4195, code-reviewer 3626, retro 3414, architect 3349, audit 2238,
  pipeline 1378, plan-arbiter 1294, coder 316.
- Project: frontend skill 5503, api skill 4516, engine skill 2603, code-reviewer-engine 1390, CLAUDE.md 917,
  `.claude/hone/retro.md` 287, `.claude/hone/audit.md` 211, coder-engine 154.

`.claude/hone/retro.md` says that the first retro after the switch records these sizes as the baseline, with no
comparison to 2026-11-30.

## Audit

No previous retro covered an audit, so all of `audit-2026-12-02.md` is new. It found no bugs. RF-003 and RF-013 were
resolved before the audit. RF-004 was resolved after it, by run 6.

| Item | Agent places (Origin) | Rule and its date | Counts as | File |
|------|-----------------------|-------------------|-----------|------|
| RF-001 | `build_entry_points` 11-07 to 11-27. `open_shadow_trading` and `open_shadow_day` 12-01 (run 1): its contract 2.11 prescribed "the keyword parameters of open_rest_trade_replay" | judgement | missing rule. The architect copied the pattern into the contract | engine skill §1.2 → R-7 |
| RF-002 | 11-06 to 11-27. `TradingRunSettings` 12-01 (run 3): its plan §2.4 prescribed one field per entry point | judgement | missing rule | api skill §1.2 → R-7 |
| RF-004 | 11-24 to 11-27 (pre-archive entry-point runs) | frontend §0 "Reuse or extend it", 2026-10-25 | ignored rule (dashboard coder and reviewer then). Removed by run 6 | none |
| RF-005 | 11-24, 11-27 | judgement | missing rule | engine skill §1.2 → R-7 |
| RF-006 | 11-25 (run 2026-11-25-1232: its plan's Writes and Tests put each entry point's cases in `test_container.py`) | engine §4.2 "When in doubt, look at the test it needs", 2026-11-05 | ignored rule: architect, coder-engine, code-reviewer-engine | → R-8 |
| RF-007 | human places; the agent place is from 11-04, before the rule | api §5.2, 2026-11-05 | not a pipeline defect | none |
| RF-008 | `plan_trade_watch` 11-30 (run 2026-11-30-1739: its plan put "each ticker starts at `request.start`, or at the session open" in `application/trade_watch.py`). `backtest_level_reactions` 11-17 (pre-archive) | engine §4.1, 2026-11-08 | ignored rule: architect, coder-engine, code-reviewer-engine | → R-8 |
| RF-009 | 11-12 | only `.claude/hone/audit.md` | missing rule (Rule question 8) | frontend skill → R-6 |
| RF-010 | `TradingRunRepository.create` 12-01 (run 3: its plan prescribed the hard-coded status; the A2 reviewer accepted it because "the plan's Do prescribes" it). `lock_next_pending` 11-10 (pre-archive). The Outbox places are human | api §6.2 "A hard-coded status", 2026-11-08 | ignored rule: architect, coder, reviewer | → R-8 |
| RF-011 | 10-31 to 11-23 | judgement | missing rule | engine skill §1.2 → R-7 |
| RF-012 | `live_trades.py` 11-30, and four model modules 12-01 (run 1) | judgement in the audit. But the coder message has said "search the package for one that already does its job" since 2026-11-24 | ignored pipeline rule, plus a missing skill rule (Rule question 9) | → R-7, R-8 |
| RF-014 | human | — | not a pipeline defect | none |
| RF-015 | 11-02, 11-03, before the rule | api §5.2, 2026-11-05 | not a pipeline defect | none |
| RF-016 | `lib/tradingDay.ts` 12-02 (run 5: its plan §2.3 defined `isActiveTradingRun` in lib). `TradingRunHeader.tsx` `RunOutcome` groups states inline (run 5) | frontend Placement rules, 2026-11-05. No rule against repeating the API | lib copy: missing rule (Rule question 8). Inline grouping: ignored rule (hone:coder, hone:code-reviewer) | → R-6, R-8 |

Rule questions:

1. Whole-share truncation (engine §4.1). Missing rule, and a trading-rule decision for you. No proposal until you decide.
2. The engine skill's tree lists `trading/info_signs/`, which has no tracked files. Wrong rule → R-5.
3. TypeError or KeyError for a missing settings field. Missing. The RF-005 refactoring answers it.
4. Whether a method name such as `lock_next_pending` counts as taking the decision (api §6.2). Missing; your call.
5. Whether a precondition on arguments is a "condition" (engine §4.1). Missing; your call.
6. When to split the mock files (frontend). Missing; your call.
7. Whether folding the engine's events into a book (`trading_run_book.py`, agent, 12-01, run 3) is a trading rule
   under api §5.3. Missing; your call: either the engine serves the book, or the skill says that a projection of
   facade events belongs to the API.
8. The frontend skill has no rule against repeating a rule the API owns → R-6.
9. The engine and api skills do not say "reuse before writing a parallel one" → R-7.

## Found

Code the runs did not change:

- One item: a settings check that lets a malformed value through, in code an agent wrote. Found by run 1. Its
  details are left out of this example.

Possibly left in merged code: run 1's engine reviewer filed three defects as NON_BLOCKING, in code the run wrote (see
R-3). Their details are left out of this example.
## Previous proposals

The previous retro's proposals were all applied on 2026-11-30, to the project's own files that now live in hone's
files (`.claude/hone/retro.md`). All six runs came after that commit, and none ran on dirty prompts.

- **R-1 (deleted tests keep their assertions): did not work.** Run 4 deleted tests, and run 6 replaced the drawer tests.
  The defect recurred in run 4 S3: "lost coverage: a false breakout level is published … The deleted
  `assert actual.signs_for(DetectorKind.FALSE_BREAKOUT)` checked more than the removed sign path." The plan had
  listed those assertions as checks of removed code only. The reviewer caught it, at the cost of 1 fix round. The
  fix is in R-11, which replaces the escape clause "checks only removed code".
- **R-2 (verbatim lines fit the line limit): not yet tested.** 2 runs reached its case: the coders of runs 1 and 4
  wrapped verbatim lines, and no amendment followed. The coder of run 4 reported its wrap as a DEVIATION (Watch).
- **R-3 ("unchanged" is compared with HEAD): worked.** The plans of runs 1, 2, 4, 5 and 6 compare with HEAD, and
  there was no stale-baseline amendment.
- **R-4 (NON_BLOCKING is not for defects): did not work** on the project's own prompts and hone 0.1.0. Defects were filed
  as NON_BLOCKING in runs 1 (S8, S10 "the AC-3 test never reaches the catch-up state its name describes", S13 "The
  `TypeError` → 2 branch has no test"), 4 (S2, S3 r3) and 5. In run 5, 7 of the 10 items in your pre-commit round
  came from reviewers' NON_BLOCKING lists, and AM-6 and AM-7 had been NON_BLOCKING at S6 and S2. Hone 0.3.0 already
  replaces R-4's text in `agents/code-reviewer.md`: a stronger classification sentence, FOUND and CHECKED. No run has
  used 0.3.0 yet. The engine's reviewer is a project file and never got that text → R-3.
- **R-5 (coders reread the claims in their comments): did not work, by the criterion.** False comments and
  docstrings recurred in runs 1 (CL-1 to CL-3), 3 (CL-1 to CL-5) and 5 (CL-1 to CL-5, and S9's DESIGN.md claim).
  Still, feature cleanup per review halved (0.44 → 0.23), and reviewers caught every item and had it fixed before the
  run ended. The removal is R-10; the report recommends keeping the text.
- **R-6 (every change after a coder report gets a review): worked.** Runs 1, 3, 4 and 5 made changes after a report,
  and each was reviewed. One gap: run 5's S10 verification step ran three coders and got no review, but it changed
  no files (Watch).
- **R-7 (read library behaviour in the installed source): not yet tested.** 2 plans cite a source (run 1 asyncio,
  run 6 TypeScript). No amendment corrected a library value.
- **R-8 (text that an addition makes false): did not work.** Run 5 AM-5: S8's chevron made DESIGN.md's "with 92px to
  spare" false, and only the S10 verification step found it. Run 5 CL-5: "the one exception" became two. The
  replacement is R-9.

## Decisions

You decided on 2026-12-02:

| Id | Decision | Where |
|----|----------|-------|
| R-1 | Sent to the hone repository; not applied as an addition | The coder message in `skills/development/SKILL.md` §2.1. The `coder-engine.md` line is dropped: the message reaches every package's coder |
| R-2 | Sent to the hone repository; not applied as an addition | `skills/architect/SKILL.md`, self-check |
| R-3 | Applied | `.claude/agents/code-reviewer-engine.md` |
| R-4 | Applied | `.claude/skills/frontend/SKILL.md` |
| R-5 | Applied | `.claude/skills/engine/SKILL.md` |
| R-6 | Applied | `.claude/skills/frontend/SKILL.md`, `.claude/hone/audit.md` |
| R-7 | Applied | `.claude/skills/engine/SKILL.md` and `.claude/skills/api/SKILL.md`, §1.2 |
| R-8 | Sent to the hone repository; not applied as an addition | The review message in `skills/development/SKILL.md`. The engine half is dropped: the message reaches both reviewers |
| R-9 | Sent to the hone repository; not applied as an addition | `skills/development/SKILL.md` §2.6 and §2.1, and `skills/architect/SKILL.md` |
| R-10 | Rejected | — |
| R-11 | Applied as an addition, and sent to the hone repository | `.claude/hone/architect.md` (new) |
| R-12 | Applied | `.claude/hone/retro.md` |
| S-1 | Deferred, until R-2 is in hone and has been tested | — |

Your reason for sending R-1, R-2, R-8 and R-9 to the hone repository rather than adding them here: put into the
messages of hone's development skill, they also reach the engine's own coder and reviewer, which an addition to the
files of hone's agents does not.

Net words applied: **+449**, which takes the prompts from 47,525 to about 47,974 words (+0.9%).

| File | Words |
|------|-------|
| `.claude/agents/code-reviewer-engine.md` | +235 |
| `.claude/skills/frontend/SKILL.md` | +106 |
| `.claude/hone/architect.md` (new) | +81 |
| `.claude/skills/api/SKILL.md` | +44 |
| `.claude/skills/engine/SKILL.md` | +28 |
| `.claude/hone/audit.md` | +4 |
| `.claude/hone/retro.md` | −49 |

Most of the growth is R-3 (a copy of hone 0.3.0's text) and R-6 and R-7 (the audit's Rule questions 8 and 9).

## Proposals

### R-1: a test for every case the Do names, named in TESTS

**For the hone repository. Sent there; not applied as an addition.**

- **Problem:** coders write the tests that Tests lists and skip other cases, branches and boundaries that the Do
  names. Where the exact value is known, they assert a fragment of it.
- **Evidence:** 16 of the 27 BLOCKING items.
  - Run 1 S13: "Missing test: exit code 0 after `all_excluded`."
  - Run 3 A2 #2: "missing test for `TradingRunRepository.list_tickers`".
  - Run 3 A3 #1: "missing test … filter `if ticker.level is not None`".
  - Run 3 A4 #2 to #5: the `min` rule tested in one direction; "no assertion on the book" on resume; "`jsonable` is
    'recursive over dicts and lists' (Do), but no test pushes a list of dicts"; "'`ticker_excluded`: once per
    ticker', but no test has two different excluded tickers".
  - Run 3 A8 #2: "Missing tests for worker-owned cases that the step's Do … name". A8 round 2 #1: the writer-failure
    branch is never reached.
  - Run 5 S3 #1, and S6 #2 to #4: "a fragment assertion where the exact value is known", "substring matches", "a
    negation where the exact facts" are known.
  - Run 5 S5 #2: no AC-12 refusal row test. S7 #1 and #2: "(missing test)".
  - 9 of the 13 fix rounds carry at least one of these items.
- **Cause:** `skills/development/SKILL.md` §2.1 item 3 (plugin), the coder message. Two parts:
  - Missing rule: item 3 says to write "the tests listed under Tests", but hone 0.3.0's reviewer blocks on "a case,
    boundary or rule that the step's Do … names and no test catches". The coder is never told so.
  - Ignored rule: "not a fragment" has been in item 3 since 2026-11-24. The fix makes it checkable, as a line in TESTS.
  - The coder message reaches every package's coder, the engine's `coder-engine` included, so the change needs no
    project file.
- **Change:** for the hone repository:
  - At the end of §2.1 item 3, in the coder message:
    > Besides the tests under Tests, every case, branch, boundary and order that the step's Do names needs a test that
    > fails when it is broken. Choose data where the wrong code gives a different result: both sides of a comparison
    > or a `min`, an order that differs from insertion order, two items for a once-only rule, the whole expected
    > value. In TESTS, name for each of them the test that fails without it.
  - In the TESTS line of the reply format, add "each case the Do names: the test that fails without it".
- **Words:** about +82 / −0, in the hone repository.
- **Expected effect:** fewer missing-test and fragment BLOCKING items. Feature blocking per review should fall from
  0.39, and fix rounds per step from 0.31.
- **Risk:** more tests per step and longer coder runs, at more minutes per step. A coder may also write tests for
  cases the Do does not really name.

### R-2: the architect checks the contract and the Do against the ACs and the decisions

**For the hone repository. Sent there; not applied as an addition.**

- **Problem:** the contract or a step's Do contradicts an AC, a decision or the declared types. The coder finds out,
  and the run stops for an escalation or an amendment.
- **Evidence:**
  - Run 1 AM-1 (S12): the Do says "on exit `aclose()` the events", but "2.10 declares `events()` as
    `AsyncIterator[LiveDayEvent]`, which has no `aclose`".
  - Run 1 AM-2 (S13): the Do's exit code for a blank key went against P-19.
  - Run 3 AM-2 (A5): the order of the Do's `attempt_end` went against P-019.
  - Run 3 A4 #1: the Do prescribed a branch that cannot be reached ("dead code").
  - Run 4 AM-2 (ESCALATE): section 2's "no facade module changes" ruled out AC-7, which needs the facade docstrings
    changed.
  - Run 5 AM-2 (ESCALATE): `tradingReviewMissingText(sessionDate, run)` has an unused parameter, which tsc's
    `noUnusedParameters` rejects. You waited 36 minutes.
  - Run 5 AM-4 (ESCALATE): 2.5 and 2.7 show only the latest command, so AC-19's "Cancelled by stop" was impossible.
    It reopened S6 and S7.
  - Run 5 AM-1: 2.9's new name `mockTradingDays` was already taken.
  - The previous Watch item: contract errors in run 9 of 2026-11-30, with 4 stops.
- **Cause:** `skills/architect/SKILL.md`, "Self-check before presenting the plan" (plugin). Missing rule: no line
  compares the contract and the Do with the ACs, the decisions and the declared types.
- **Change:** for the hone repository, two lines at the end of the self-check list:
  > - Every AC can be met by the contract as written: for each AC, name the contract items that produce what it
  >   observes, and check that no contract line (a signature, a type, "no changes to X", the one item a view shows)
  >   rules it out.
  > - Every Do agrees with the contract and the decisions: it follows each decision's cases, values and order, calls
  >   only what the declared types offer and uses every parameter the contract declares; every name it adds is free
  >   in its module (search for it).
- **Words:** +88 / −0.
- **Expected effect:** fewer escalations and contract amendments. Amendments per step in feature runs should fall from
  0.33, and escalations should approach 0.
- **Risk:** a longer self-check, so more architect time. A self-check line that is read and not done.

### R-3: the engine's reviewer classifies findings as hone 0.3.0 does

**Project file.**

- **Problem:** the "Pipeline reviews" section of `.claude/agents/code-reviewer-engine.md` copies hone 0.1.0's
  categories. It has no "test that cannot fail", no "case … no test catches", no FOUND and no CHECKED, and its
  NON_BLOCKING does not exclude defects. So the engine's reviewer files defects as NON_BLOCKING.
- **Evidence:**
  - Run 1 S10: "the AC-3 test never reaches the catch-up state its name describes".
  - Run 1 S13: "The `TypeError` → 2 branch has no test". Two more are under Found.
  - Run 1 S8: two defects, under Found.
  - Run 4 S3 r3: a vacuous equality test called "optional". Run 4 S2: a docstring looser than the code.
  - Some of these may still be in the code (Found).
- **Cause:** `.claude/agents/code-reviewer-engine.md` (project). Missing rule: it never got the 0.3.0 text. As a
  project agent, it does not read the plugin's `agents/code-reviewer.md`.
- **Change:** in "## Pipeline reviews", bring the classification bullets up to hone 0.3.0's PIPELINE REVIEWS, word
  for word:
  - BLOCKING: after "lost test coverage;" add "a test that cannot fail; a case, boundary or rule that the step's Do,
    the contract or a requirement the step covers names and no test catches;".
  - PLAN_PROBLEM: append "So is a defect of the step that the plan's text forces, such as a test that cannot fail
    which the plan says to keep as it is: quote that text."
  - Add the FOUND bullet and the CHECKED bullet of 0.3.0, verbatim.
  - Replace NON_BLOCKING with 0.3.0's: "nothing is wrong, but it could be better: a clearer name, a simpler shape. A
    suggestion, never a defect. An item that says something is false, stale, untested, unable to fail or broken in a
    reachable case is not NON_BLOCKING, however small it is or however acceptable it seems: it belongs to a category
    above."
  - Verdict: "with CLEANUP, FOUND and NON_BLOCKING listed". Also "Write every BLOCKING, CLEANUP and FOUND item so
    that it stands alone".
- **Words:** +246 / −13.
- **Expected effect:** no defect in an engine reviewer's NON_BLOCKING list. Engine blocking per review may rise from
  0.11, and Found items get recorded.
- **Risk:** more engine fix rounds. The copy has to be synced by hand on each hone update (see Watch).

### R-4: dashboard steps that change the look are checked in the browser, in Done when

**Project file.**

- **Problem:** dashboard steps that change how the UI looks pass without anyone seeing them rendered. Layout defects
  then turn up in later steps, in the verification step or in your pre-commit round.
- **Evidence:**
  - Run 5 S6 #1: in `RunOutcome`, the caution svg sits in a `<p>` and renders on its own line (Tailwind preflight's
    `display:block`). S6 round 2 #1: the reason text does not wrap.
  - Run 5 AM-6: the aria-disabled switch has no visual cue. It was NON_BLOCKING at S6, and S10 found it in the
    browser.
  - Run 5: the dev server was left running.
  - The previous Watch item: visual checks at 375px.
- **Cause:** `.claude/skills/frontend/SKILL.md`, "Tests and tooling" (project). Ignored rule: "Visual inspection is not
  testing … Run `npm run dev:mocked` and inspect it". It sits in the skill's task workflow, which a pipeline step's
  Done when replaces (CLAUDE.md, "Skill workflows run only in the Execution Phase"). So it never runs in a step.
- **Change:** append to that bullet:
  > In a `/hone:development` plan, this check is a Done when item of every step that changes the look: the route, the
  > widths (375px and 1280px) and what to look at. The coder reports what it saw and stops the dev server.
- **Words:** +41 / −0.
- **Expected effect:** visual BLOCKING items and late visual amendments in dashboard feature runs stop.
- **Risk:** a few more minutes per dashboard step that changes the look.

### R-5: remove the stale `info_signs/` line from the engine skill's tree

**Project file. A removal.**

- **Problem:** the tree describes a directory that does not exist.
- **Evidence:** audit 2026-12-02, Rule question 2. `git ls-files packages/engine/core/trading/info_signs` prints
  nothing; only an untracked `__pycache__` is there.
- **Cause:** `.claude/skills/engine/SKILL.md` §4.2 (project). Wrong rule.
- **Change:** delete the tree line for `info_signs/`, "Ticker values shown beside the levels, never used to select
  them".
- **Words:** +0 / −13.
- **Expected effect:** no plan or coder puts code in `trading/info_signs/`, and the Rule question closes.
- **Risk:** none.

### R-6: the dashboard reads a rule the API owns, instead of repeating it

**Project file.**

- **Problem:** the dashboard derives again what the API already decides, such as the states of a run that are active
  and the bounds of a request. When the API changes, the two copies drift.
- **Evidence:**
  - Audit 2026-12-02, RF-009: the backtest form repeats the limits the API owns (agent, 11-12).
  - RF-016: `isActiveTradingRun` in `lib/tradingDay.ts` repeats the API's `_ACTIVE_RUN_STATES` (agent, 12-02, run 5;
    the plan's §2.3 defined it).
  - Rule question 8.
- **Cause:** `.claude/skills/frontend/SKILL.md`, Placement rules (project). Missing rule: "status decisions → a pure
  function in `src/lib/`" even sends such a rule to lib. Today only `.claude/hone/audit.md` names the case.
- **Change:**
  - New first Placement bullet:
    > - **Rule the API owns** (which run states are active or over, the bounds of a request field, a status the API
    >   decides) → read from the API's response, never derived again from the raw values it sends. When the response
    >   lacks it, the API adds it first; the dashboard keeps no copy of the API's sets or limits.
  - In "Domain rule or calculation", "status decisions" becomes "status decisions that the API does not make".
  - `.claude/hone/audit.md`, "Across packages": append "(frontend skill, Placement rules)" to the dashboard line.
- **Words:** +68 / −0.
- **Expected effect:** no new audit item of the RF-009 or RF-016 kind in agent-written code after this commit.
- **Risk:** some dashboard features need an API change first, which makes plans larger.

### R-7: the engine and api skills say to reuse before writing a parallel one

**Project files.**

- **Problem:** coders and architects copy the "one parameter or field per entry point" shape into every new consumer,
  and write their own validators and conversions next to existing ones.
- **Evidence:**
  - Audit 2026-12-02. RF-001: `open_shadow_trading` and `open_shadow_day` (agent, 12-01, run 1; the contract 2.11
    prescribed it). RF-002: `TradingRunSettings` (agent, 12-01, run 3; plan §2.4).
  - RF-005 (agent, 11-24 and 11-27), RF-011 (agent, 10-31 to 11-23) and RF-012 (agent, 11-30 and 12-01).
  - Rule question 9: "Engine skill §1.4 and api skill §1.4 forbid copying a misplaced pattern, but these items are
    judgement findings (duplication)".
- **Cause:** `.claude/skills/engine/SKILL.md` §1.2 and `.claude/skills/api/SKILL.md` §1.2 (project). Missing rule:
  §1.2 item 5, "Follow those conventions", even invites the copy. The frontend skill's §0 has the reuse rule.
- **Change:** in both §1.2 "Existing Patterns Have Priority", add as item 6:
  > Reuse or extend an existing record, helper, validator or conversion instead of writing a parallel one. Values
  > that already travel together (the entry point settings) travel as their existing record: a new consumer takes
  > that record, never one parameter or field per member.
- **Words:** +88 / −0 (44 in each skill).
- **Expected effect:** no new RF-001, RF-002 or RF-012 places in agent-written code. Plans pass the settings
  record.
- **Risk:** a coder extends a record beyond its concept to reuse it. The engine's Placement rules (Concept) limit that.
- **Overlap:** the coder message already says "search the package for one that already does its job". The skill line
  also reaches the architect and the reviewers, who do not read that message.

### R-8: reviewers name the Placement rule of each new rule or helper in CHECKED

**For the hone repository. Sent there; not applied as an addition.** It goes into the review message of
`skills/development/SKILL.md`.

- **Problem:** reviewers pass code that breaks a rule of the package skill, sometimes because the plan prescribed it.
- **Evidence:**
  - Audit 2026-12-02. RF-010: the run 3 A2 reviewer accepted the hard-coded `STARTING` because "the plan's Do
    prescribes" it. The api §6.2 rule dates from 2026-11-08.
  - RF-008: `plan_trade_watch` (run 2026-11-30-1739, after engine §4.1).
  - RF-006: the container tests (after the 11-05 rule).
  - RF-012: validators copied in runs 1 and 2026-11-30-1739, after the coder rule of 11-24.
  - RF-016: inline state grouping in `RunOutcome` (run 5, after the Placement rule of 11-05).
- **Cause:** ignored rules.
  - Hone 0.3.0's PLAN_PROBLEM already covers a plan that contradicts the package skill.
  - The architect's self-check already says "placed by the package skill's Placement rules".
  - Nothing makes the reviewer show that it checked. The fix is a line in CHECKED.
  - The review message reaches every package's reviewer, the engine's `code-reviewer-engine` included, so the change
    needs no project file.
- **Change:** for the hone repository, in the review message of `skills/development/SKILL.md`, next to the CHECKED
  field of its reply format:
  > - **Placement is checked, not assumed.** In CHECKED, name for each business rule, record, helper, validator or
  >   constant the step adds the package skill's Placement rule it follows and the search that found no existing one
  >   to reuse. Code that the plan prescribes against those rules is PLAN_PROBLEM: quote the plan's text; never accept
  >   it because the plan says so.
- **Words:** +59 / −0, in the hone repository.
- **Expected effect:** placement items stop appearing in the audit for code an agent wrote after this commit. Plan
  misplacements become arbitrations during the run.
- **Risk:** longer reviews, and more PLAN_PROBLEM arbitrations.

### R-9: text that a step makes false outside Writes is a collateral fix (replaces R-8 of 2026-11-30)

**For the hone repository. Sent there; not applied as an addition.**

- **Problem:** the architect cannot list every sentence that a step's change makes false. Each one it misses costs an
  arbitration, and in run 4 a loop stop.
- **Evidence:**
  - Run 4 AM-1 to AM-3, all in S3. The third arbitration stopped the step, and you had to answer: "one more missed
    sentence in `trading/custom_level.py`" (AM-3.1: "the file's module docstring ma[kes] …").
  - Run 5 AM-5: DESIGN.md's "with 92px to spare" became 68px after S8's chevron.
  - Run 5 CL-5: "the one exception" became two.
  - R-8 of 2026-11-30 (architect follow-through for additions) did not work.
- **Cause:** `skills/development/SKILL.md` §2.6 rule b (plugin). Missing rule: collateral covers follow-through for
  symbols, not for text. The coder sees the code after the change and could fix the text, but must report a
  PLAN_DEFECT instead.
- **Change:** for the hone repository:
  - Add a case to rule b of §2.6, the block pasted into every coder and review message: "a comment, docstring, doc
    line or test name that this step's change makes false -> reworded to describe the code after the change".
  - In this project, `DESIGN.md` sits at the repository root, outside `packages/dashboard`, so rule a keeps it out. Once
    hone has rule b, one line in `.claude/hone/development.md` can count `DESIGN.md` as part of the dashboard for rule
    a.
  - The other hone changes:
    - In §2.1, "search your Writes for text that lists or counts the old members" becomes "search the package for
      …", fixed in Writes or as collateral.
    - Remove R-8's sentence from `skills/architect/SKILL.md`: "Do the same for what a step adds: … with their new
      wording in the Do."
  - Rule c (no behaviour, no assertion) and rule d (nothing in section 2) stay, so run 4 AM-2 (the facade contract)
    would still escalate.
- **Words:** about +26 / −46, in the hone repository.
- **Expected effect:** fewer text-only amendments. Removal runs should drop from 0.75 amendments per step, and loop
  stops on missed sentences should end.
- **Risk:** a coder rewords text outside Writes wrongly. The reviewer checks every COLLATERAL entry, so this would
  show up as more CLEANUP.

### R-10: remove the reread checklist of R-5 (2026-11-30)

**For the hone repository. A removal, so it cannot be an addition.**

- **Problem:** R-5 did not work by the criterion: false comments recurred in runs 1, 3 and 5. The reviewers' CLEANUP
  category is the check that catches them.
- **Evidence:** runs 1 (CL-1 to CL-3), 3 (CL-1 to CL-5) and 5 (CL-1 to CL-5). All were caught in review and fixed
  before the run ended. Against this: feature cleanup per review fell from 0.44 to 0.23 while the text was in place.
- **Cause:** `skills/development/SKILL.md` §2.1, the coder message (plugin). Redundant with the reviewers' CLEANUP.
- **Change:** delete "Before you reply, reread each one you wrote or changed and check every claim in it against the
  code: each count, list, value and constant; each "every", "all", "each", "only" and "whatever"; each condition
  ("when", "only when"), order and guarantee ("nothing is missing")." The sentence before it stays.
- **Words:** +0 / −43.
- **Expected effect:** a shorter coder message.
- **Risk:** cleanup per review may climb back toward 0.44. **Recommendation: reject.** The rate halved while the text
  was in place, and the items cost no fix round.

### R-11: an assertion on removed code keeps what it implies about kept behaviour (replaces part of R-1 of 2026-11-30)

**For the hone repository. Applied here as an addition, and sent there.** The addition is
`.claude/hone/architect.md`.

- **Problem:** a deleted assertion on removed code can be the only thing that makes a kept assertion meaningful, for
  example a non-empty sign list that proves a level was published. The plan calls such tests "checks only removed
  code", so the coverage is lost.
- **Evidence:** run 4 S3, reviewer #1: "The deleted `assert actual.signs_for(…)` checked more than the removed sign
  path … the list was non-empty exactly when the analysis published a level". #2: "The deleted `assert sign.calls`
  … made `result.levels == baseline.levels` more than a comparison of two empty collections."
- **Cause:** `skills/architect/SKILL.md`, the self-check line on deleted tests (plugin). Its escape clause "A test that
  checks only removed code says so" let it through.
- **Change:**
  - New `.claude/hone/architect.md` entry, under "## R-11 (retro 2026-12-02)":
    > - An assertion on removed code that also implies kept behaviour (a list that is non-empty only when a level is
    >   published, a call made only when there is output) is listed with that implication and the test that asserts it
    >   afterwards; a deleted test "checks only removed code" only when its assertions imply nothing about kept
    >   behaviour.
  - For the hone repository: this text replaces "A test that checks only removed code says so."
- **Words:** +57 / −0 as an addition. For the hone repository, +57 / −9.
- **Expected effect:** no lost-coverage BLOCKING in steps that delete tests.
- **Risk:** longer Removes lists in removal plans.

### R-12: remove the "Prompt sizes" section of `.claude/hone/retro.md`

**Project file. A removal.**

- **Problem:** the section applies only to the first retro after the switch, and that is this retro. From now on its
  case does not exist.
- **Evidence:** "The first retro after the switch cannot compare prompt sizes with the retro of 2026-11-30: it records
  the new sizes as the baseline". This report records them.
- **Cause:** `.claude/hone/retro.md` (project). Redundant.
- **Change:** delete the section "## Prompt sizes" with its paragraph.
- **Words:** +0 / −48.
- **Expected effect:** the next retro compares prompt sizes with this baseline.
- **Risk:** none.

### Words

As proposed, before your decisions:

| Proposals | Added | Removed |
|-----------|-------|---------|
| Project files and additions (R-1 to R-9, R-11, R-12) | 845 | 74 |
| For the hone repository only (R-10, and R-9's and R-11's removals) | — | 98 |

If every project proposal had been applied, the prompts would have grown by about 770 words, about 1.6%.

- R-3 (233 net) is a copy of text that hone already holds.
- R-1, R-2 and R-8 address the three largest defect classes of these runs and of the audit: missing tests, contract
  errors and ignored placement rules.
- R-6 and R-7 answer audit Rule questions that only you can close.

What was applied, +449 net, is in Decisions.

## Weakens a safeguard

### S-1: the arbiter may amend section 2 when the change only removes what no requirement uses

**For the hone repository.** It could be an addition in `.claude/hone/plan-arbiter.md`.

- **Problem:** the arbiter escalates contract fixes that any reader would make the same way, and the run waits for
  you.
- **Evidence:**
  - Run 4 AM-2: the facade docstrings describe removed trends and ATR. You chose A, the arbiter's own proposal.
  - Run 5 AM-2: `sessionDate` is unused. You answered "b, drop the parameter" after a 36-minute wait.
- **Cause:** `agents/plan-arbiter.md` (plugin): "You escalate … anything in section 2 (Contract)". This is the
  protected rule "the user owns … the contract".
- **Change:** add to that rule:
  > Exception: you may amend section 2 yourself when the change only removes what no requirement uses (a declared
  > parameter no AC or decision reads) or rewords text of a contract module that describes behaviour the plan
  > removes. Say so in the amendment's reason; anything else in section 2 is still escalated.
- **Words:** +51 / −0.
- **Expected effect:** fewer escalations and less waiting.
- **Risk:** the arbiter changes a contract you wanted to own, and the line "no requirement uses" needs judgement.
- **Recommendation: defer.** R-2 prevents these errors when the plan is written. Revisit if this kind of escalation
  recurs once R-2 is in place.

## Watch

1. **Compaction broke the message templates** (run 5). After the orchestrator's context was compacted, its messages
   left the templates, and 18 sub-agents went unlogged.
2. **A verification step with no review** (run 5 S10). Three coder runs and no review; it changed no files.
3. **A verbatim wrap reported as a DEVIATION** (run 4). The coder message says a wrap is not a deviation.
4. **Progress table drift** (run 5). CL-4 and CL-5 still show "open" although they were fixed. This was a previous
   Watch item, and it recurred.
5. **The import-linter ignore list** (run 3 AM-1). `pyproject.toml`'s `ignore_imports` was missing from Writes when
   the composition root imports a new adapter module.
6. **Caught errors logged nowhere** (run 3 A8 #1), although api skill §8 and §9.3 cover it. A single ignored rule,
   caught in review.
7. **The 44px control size** (run 5 S5 #1). The Do said every control uses `controlSizeClass`, and the ticker link
   did not.
8. **A missing tool** (run 5 S5). A coder called `bash` instead of `Bash`, once.
9. **Your pre-commit round** (run 5). 7 of its 10 items came from reviewers' NON_BLOCKING lists under hone 0.1.0.
   Check this under 0.3.0.
10. **The engine reviewer's copy of the plugin text** (R-3). Every hone update can change PIPELINE REVIEWS, so each
    retro should diff the copy against it. If hone moves the classification itself into the review message, as R-8
    goes there, the copy becomes a removal.
11. **Previous Watch items not seen this time:** a coder dropping a log key, a hook failure that only verification
    found, the orchestrator deciding scope, and a placeholder sub-agent.

Tooling, for the hone repository:

- **T-6 recurred, at scale.** The logging hook matches the message templates only, and missed 18 sub-agents in run 5.
  It could also match by `agent_type`: the package coders and reviewers in `hone config`, and `hone:plan-arbiter`.
- **The polls metric miscounts.** It counts Python `while` loops inside heredocs as polls.
- **The page writer leaves some Markdown raw.** `hone retro-page` shows these as literal text; this report now avoids
  all four:
  - bold text that contains a code span;
  - a code span that runs over a line break;
  - a table whose first header cell is empty;
  - a quoted numbered list, which restarts at 1.
