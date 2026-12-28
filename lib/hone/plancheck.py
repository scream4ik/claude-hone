"""`hone check-plan`: the mechanical items of the architect's self-check, all at once.

The architect checked these by hand, a search and an edit per turn, and every turn re-sends its whole conversation.
This command reads plans/implementation-plan.md (and plans/requirements.md, when there is one) and reports:

- problems: a missing section or step field, a step missing from the execution graph or the graph naming one the
  plan lacks, a step whose dependencies or waves disagree, a file of a step's Writes that its row in the graph leaves
  out, two steps of a wave that write the same file, an Agent /
  skill cell that is no package's coder, skill and reviewer in `hone config`, an AC or REQ left uncovered, a decision
  without By, Why or Rejected, an AC row without Protects, Does not cover or Met by, a git command of a Done when
  that names a file inside a git submodule from the main repository;
- lines to look at: number words, "(<digit>)" and line numbers, which the plan should not hard-code unless they name
  no count;
- phrases that build on existing code: "like `X`", "as `X` does", "the same … as `X`", "copy of", in a step's Do or
  Tests. A plan that says "built like X" gets a second copy of X's helpers, which passes review because the plan asked
  for it; each phrase must name the function the step calls, or a step that first moves that code to a shared module;
- rules left to existing tests: a sentence of Tests that says an existing or unchanged test covers something, and a
  step that covers a REQ or an AC with no test of its own. Such a test is often named after the rule and passes with
  the rule broken, which nobody sees before the review;
- files that git ignores: a new file of a step's Writes that an ignore rule matches. The step's tests pass with it, and
  the commit leaves it out.

It judges nothing that needs reading: the Removes searches, the contract against the Do, the placement of logic.
It exits 1 when it finds a problem, so that a script can tell.

Standard library only.
"""

import fnmatch
import re
from pathlib import Path

from hone import archive, config, plandoc, repos

SECTIONS = ("Decisions", "Contract", "Execution graph", "Steps", "Stop conditions", "Acceptance-criteria coverage",
            "Out of scope")  # fmt: skip
STEP_FIELDS = ("Covers", "Depends on", "Writes", "Do", "Done when")
STEP_HEAD = re.compile(r"###\s+[*`]*([A-Z][\w.-]*)[*`]*\s*[:.—–-]")
STEP_ID = re.compile(r"\b[A-Z][A-Z0-9]*-?\d+\b")  # S1, E2, A10, X1, ENG-1
# "`coder` / skill; review: `reviewer`", the skill possibly followed by a note: "frontend (+ impeccable)".
AGENT_CELL = re.compile(r"`?([\w:.-]+)`?\s*/\s*`?([\w:.—-]+)`?[^;]*;\s*review:\s*`?([\w:.-]+)`?")
NO_SKILL = ("—", "-", "none")
NUMBER_WORDS = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty)\b", re.IGNORECASE
)
HARD_CODED = re.compile(r"\(\d+\)|\blines? \d+|\.\w{1,4}:\d+\b")
# A phrase of a Do or Tests field that builds on existing code: "built like `client.py`", "as `load_orders` does",
# "the same load and abort sequence as `useOrders`", "a copy of", "mirrors `X`", "modelled on `X`".
BUILDS_ON = re.compile(
    r"\blike `[^`]+`|\bas (?:the )?`[^`]+`(?: [\w`./-]+){0,4} (?:does|do|did)\b|\bthe same\b[^.;`]{0,60}?\bas `[^`]+`"
    r"|\bcop(?:y|ies) of\b|\bmirror(?:s|ing)? `[^`]+`|\bmodel(?:l)?ed on `[^`]+`|\bpattern of `[^`]+`",
    re.IGNORECASE,
)
# A sentence of a Tests field that leaves a rule to a test the project has: "the existing tests of X cover it",
# "`test_a.py` proves item 3 and does not change", "`test_b.py` passes unchanged. They pin every line".
SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=[A-Z`\"(-])")
OLD_TEST = re.compile(r"\b(?:existing|unchanged|unedited|do(?:es)? not change|as they are)\b", re.IGNORECASE)
PROVES = re.compile(r"\b(?:cover|catch|prove|pin|protect|guard|check|show|keep)(?:s|es)?\b", re.IGNORECASE)
CLAIM_CHARS = 240
SAME_TESTS = re.compile(r"(?:They|It|These)\b")
ABOUT_TESTS = re.compile(r"test|\bcases?\b", re.IGNORECASE)
NO_TESTS = re.compile(r"none\b", re.IGNORECASE)
# A path in a Writes cell or field, with or without backticks: `a/b.py`, src/x/, src/x/*, DESIGN.md.
# A git command in backticks, run from the main repository: `git diff --exit-code HEAD -- a.py`, `rtk git ls-files`.
GIT_COMMAND = re.compile(r"`((?:rtk )?git (?!-C\b)[^`]*)`")
PATH = re.compile(r"(?<![\w/.-])((?:[\w.@*-]+/)+[\w.@*-]*|[\w@*-]+\.[A-Za-z]{1,5})(?![\w/-])")


def left_to_tests(tests, covers):
    """The sentences of TESTS, a step's Tests field on one line, that leave a rule to an existing test; for a step
    that has no test of its own but COVERS a REQ or an AC, the start of the field."""
    if NO_TESTS.match(tests):
        return [tests] if any(ident.startswith(("REQ-", "AC-")) for ident in covers) else []
    sentences = SENTENCE_END.split(tests)
    found = []
    for sentence, after in zip(sentences, [*sentences[1:], ""]):
        claim = f"{sentence} {after}" if SAME_TESTS.match(after) else sentence
        if OLD_TEST.search(sentence) and ABOUT_TESTS.search(sentence) and PROVES.search(claim):
            found.append(claim)
    return found


def table(lines):
    """The first table of LINES as (line index, row) pairs, each row a dict of its cells by header name."""
    start = next((i for i, line in enumerate(lines) if line.lstrip().startswith("|")), None)
    if start is None:
        return []
    header = [name.lower() for name in plandoc.cells(lines[start])]
    rows = []
    for i in range(start + 1, len(lines)):
        if not lines[i].lstrip().startswith("|"):
            break
        if plandoc.SEPARATOR.match(lines[i]):
            continue
        row = plandoc.cells(lines[i])
        rows.append((i, dict(zip(header, row + [""] * (len(header) - len(row))))))
    return rows


def blank(cell):
    return not cell.strip("*` ")


def step_ids(text):
    return STEP_ID.findall(text)


def field_value(block, name):
    """A step's field without its `- **<name>:**` label."""
    return re.sub(r"^\s*-\s+\*\*[^*]+\*\*\s*", "", plandoc.field(block, name))


def paths(text):
    return [p.rstrip(".,;:") for p in PATH.findall(text.replace("`", " "))]


def names(path, graph_paths):
    """Whether a path of the execution graph names PATH: the same path, one relative to its package or folder
    (`services/x.py` for `packages/api/tf_api/services/x.py`), a folder that holds it (`src/x/`) or a pattern
    (`src/x/*`)."""
    for named in graph_paths:
        if named.endswith("/"):
            if path.startswith(named) or f"/{named}" in f"/{path}":
                return True
        elif "*" in named:
            if fnmatch.fnmatch(path, named) or fnmatch.fnmatch(path, f"*/{named}"):
                return True
        elif path == named or path.endswith(f"/{named}") or named.endswith(f"/{path}"):
            return True
    return False


def check(root):
    """The problems, the lines to look at and the phrases that build on existing code of the plan in ROOT/plans, as
    three lists of text."""
    plans = Path(root) / "plans"
    plan = plandoc.read_lines(plans / "implementation-plan.md")
    if not plan:
        raise SystemExit(f"No plans/implementation-plan.md in {root}: there is no plan to check.")
    requirements = plandoc.read_lines(plans / "requirements.md")
    problems = []

    for number, title in enumerate(SECTIONS, 1):
        if not plandoc.h2_section(plan, number):
            problems.append(f"Section {number} ({title}) is missing: the plan has no `## {number}. …` heading.")

    # Steps (section 4) and the execution graph (section 3).
    steps_section = plandoc.h2_section(plan, 4)
    steps = [m.group(1) for m in map(STEP_HEAD.match, steps_section) if m]
    covers = {}
    builds_on = []
    left = []
    subs = repos.submodules(root)
    for step in steps:
        block = plandoc.step_block(steps_section, step)
        for name in STEP_FIELDS:
            if not plandoc.field(block, name):
                problems.append(f"{step}: no {name} field.")
        covers[step] = plandoc.ids_in(field_value(block, "Covers"), ranges=True)
        problems += submodule_problems(step, field_value(block, "Done when"), root, subs)
        for claim in left_to_tests(" ".join(field_value(block, "Tests").split()), covers[step]):
            left.append(f"{step}: {claim[:CLAIM_CHARS]}{'…' * (len(claim) > CLAIM_CHARS)}")
        for name in ("Do", "Tests"):
            text = " ".join(field_value(block, name).split())
            for match in BUILDS_ON.finditer(text):
                start, end = max(match.start() - 40, 0), min(match.end() + 60, len(text))
                builds_on.append(f"{step} {name}: {'…' * (start > 0)}{text[start:end]}{'…' * (end < len(text))}")

    graph = {row.get("step", "").strip("*` "): row for _, row in table(plandoc.h2_section(plan, 3))}
    for step in steps:
        if step not in graph:
            problems.append(f"{step}: not in the execution graph (section 3).")
    for step in graph:
        if step and step not in steps:
            problems.append(f"{step}: in the execution graph, but section 4 has no `### {step}:` step.")

    waves = {}
    for step, row in graph.items():
        try:
            waves[step] = int(row.get("wave", "").strip("*` "))
        except ValueError:
            problems.append(f"{step}: its wave in the execution graph is not a number: {row.get('wave')!r}.")
    files_by_wave = {}
    for step, row in graph.items():
        depends = step_ids(row.get("depends on", ""))
        field_depends = step_ids(field_value(plandoc.step_block(steps_section, step), "Depends on"))
        if step in steps and sorted(depends) != sorted(field_depends):
            problems.append(
                f"{step}: Depends on differs between the execution graph ({', '.join(depends) or 'none'}) and the"
                f" step ({', '.join(field_depends) or 'none'})."
            )
        for dep in depends:
            if dep not in graph:
                problems.append(f"{step}: depends on {dep}, which the execution graph does not hold.")
            elif step in waves and dep in waves and waves[dep] >= waves[step]:
                problems.append(
                    f"{step} (wave {waves[step]}) depends on {dep} (wave {waves[dep]}): not an earlier wave."
                )
        if step in steps:
            graph_paths = paths(row.get("writes", ""))
            missing = [p for p in paths(field_value(plandoc.step_block(steps_section, step), "Writes"))
                       if not names(p, graph_paths)]  # fmt: skip
            if missing:
                problems.append(
                    f"{step}: its row in the execution graph leaves out {', '.join(f'`{p}`' for p in missing)} of its"
                    " Writes. The orchestrator takes a step's files from that row: name every file, by path, a folder"
                    " or a pattern, not in words such as 'their tests'."
                )
        for path in re.findall(r"`([^`]+)`", row.get("writes", "")):
            files_by_wave.setdefault((waves.get(step), path), []).append(step)
    for (wave, path), writers in files_by_wave.items():
        if len(writers) > 1:
            problems.append(f"Wave {wave}: {', '.join(writers)} all write `{path}`; one must depend on the other.")

    problems += agent_problems(root, graph)
    problems += coverage_problems(plan, requirements, steps, covers)

    for _, row in table(plandoc.h2_section(plan, 1)):
        ident = row.get("id", "").strip("*` ")
        if not re.match(r"(user|architect)\b", row.get("by", "").strip("*` ").lower()):
            problems.append(f"{ident}: By is {row.get('by', '')!r}, not user or architect.")
        for name in ("why", "rejected"):
            if blank(row.get(name, "")):
                problems.append(f"{ident}: no {name.capitalize()} (write — when there is nothing to say).")

    look_at = []
    for i, line in enumerate(plan, 1):
        if line.startswith("|") and plandoc.SEPARATOR.match(line):
            continue
        hits = NUMBER_WORDS.findall(line) + HARD_CODED.findall(line)
        if hits:
            look_at.append(f"{i}: {', '.join(dict.fromkeys(h.lower() for h in hits))}: {line.strip()[:110]}")
    return problems, look_at, builds_on, left


def submodule_problems(step, done_when, root, subs):
    """A git command of DONE WHEN, run from the main repository, that names a path inside a git submodule: there git
    fails ("Pathspec is in submodule") or sees the submodule as one entry."""
    problems = []
    for command in GIT_COMMAND.findall(done_when) if subs else []:
        for path in PATH.findall(command):
            sub, inner = repos.owner(root, path, subs)
            if sub and inner != ".":
                problems.append(
                    f"{step}: Done when `{command}` names {path}, inside the git submodule {sub}, from the main"
                    f" repository, where git does not see that file. Run it there: `git -C {sub} …` with the path"
                    f" relative to {sub} ({inner})."
                )
                break
    return problems


def agent_problems(root, graph):
    try:
        packages = config.load(root)["packages"]
    except config.ConfigError as error:
        return [f"`hone config` fails, so no Agent / skill cell was checked: {error}"]
    known = {(p["coder"], p.get("skill") or None, p["reviewer"]) for p in packages}
    problems = []
    for step, row in graph.items():
        cell = next((value for name, value in row.items() if "skill" in name), "")
        match = AGENT_CELL.search(cell)
        if not match:
            problems.append(f"{step}: Agent / skill is not `<coder>` / <skill>; review: `<reviewer>`: {cell!r}.")
            continue
        coder, skill, reviewer = match.group(1), match.group(2).strip(), match.group(3)
        if (coder, None if skill in NO_SKILL else skill, reviewer) not in known:
            problems.append(
                f"{step}: `{coder}` / {skill}; review: `{reviewer}` is no package's coder, skill and reviewer in"
                " `hone config`."
            )
    return problems


def coverage_problems(plan, requirements, steps, covers):
    problems = []
    coverage = table(plandoc.h2_section(plan, 6))
    covered_acs = set()
    for _, row in coverage:
        ac = next(iter(plandoc.ids_in(row.get("ac", ""))), row.get("ac", "")[:20])
        covered_acs.add(ac)
        for name in ("protects", "does not cover"):
            if blank(row.get(name, "")):
                problems.append(f"{ac}: no {name.capitalize()} in section 6 (write — when it covers every case).")
        if blank(row.get("met by", "").replace("—", "")):
            problems.append(
                f"{ac}: no Met by in section 6: name the contract items (section 2) that produce what it observes."
            )
        named = step_ids(row.get("step(s)", "") or row.get("steps", ""))
        if not named:
            problems.append(f"{ac}: section 6 names no step for it.")
        for step in named:
            if step not in steps:
                problems.append(f"{ac}: section 6 names {step}, which section 4 does not hold.")
    if requirements:
        defined = plandoc.items(requirements)
        stepped = {ident for ids in covers.values() for ident in ids}
        for ident in defined:
            if ident.startswith("AC-") and ident not in covered_acs:
                problems.append(f"{ident}: in plans/requirements.md, but not in section 6.")
            if ident.startswith("REQ-") and ident not in stepped:
                problems.append(f"{ident}: no step's Covers names it.")
    return problems


def ignored_files(root):
    """A line for each file of a step's Writes that git ignores, unless a step writes the ignore file too. For a folder
    (`src/logs/`, `src/logs/*`) it asks about a new file in it."""
    plan = plandoc.read_lines(Path(root) / "plans" / "implementation-plan.md")
    writes = {}  # path: the steps that write it
    for _, row in table(plandoc.h2_section(plan, 3)):
        for path in paths(row.get("writes", "")):
            writes.setdefault(path, []).append(row.get("step", "").strip("*` "))
    asked = {}  # the path to ask git about: the path as the plan writes it
    for path in writes:
        probe = re.sub(r"/\**$", "/new-file", path)
        if "*" not in probe and not path.startswith("plans/"):  # hone keeps plans/ out of git itself
            asked[probe] = path
    lines = []
    for probe, (source, number, pattern) in repos.ignored(root, asked).items():
        if not names(source, writes):
            path = asked[probe]
            what = "a new file in it" if probe != path else "it"
            steps = ", ".join(dict.fromkeys(writes[path]))
            lines.append(f"{steps}: `{path}`: {what} is ignored by `{pattern}` ({source}, line {number}).")
    return lines


def cmd_check_plan(args):
    root = archive.worktree_root()
    problems, look_at, builds_on, left = check(root)
    ignored = ignored_files(root)
    print(
        f"plans/implementation-plan.md: {len(problems)} problems, {len(look_at)} lines to look at,"
        f" {len(builds_on)} phrases that build on existing code, {len(left)} rules left to existing tests,"
        f" {len(ignored)} files that git ignores."
    )
    if problems:
        print("\nProblems (fix every one):\n")
        print("\n".join(f"- {p}" for p in problems))
    if look_at:
        print(
            "\nLines to look at: number words, (<digit>) and line numbers. Replace a count with the list it counts and"
            " a line number with the symbol; leave a line whose number counts nothing.\n"
        )
        print("\n".join(f"- {line}" for line in look_at))
    if builds_on:
        print(
            "\nBuilds on existing code: for each, the step calls the function it names, or an earlier step moves that"
            " code to a shared module, in its Writes, which this step then calls. Never a second copy of private"
            " helpers; a copy that a package boundary forces names the test that pins the two equal.\n"
        )
        print("\n".join(f"- {line}" for line in builds_on))
    if left:
        print(
            "\nLeft to existing tests: for each rule the step covers, read the test: its data and its assertions. Name"
            " in Tests the test that fails when the rule is broken; when none does, add the case, with its file in"
            " Writes. Leave a line that is about no rule.\n"
        )
        print("\n".join(f"- {line}" for line in left))
    if ignored:
        print(
            "\nIgnored by git: the step's tests pass with these files, and its commit leaves them out. For each, change"
            " the ignore rule, with the ignore file in the step's Writes and the change in its Do, or give the file"
            " another place. Leave a file that is meant to stay out of git, and a folder that gets no new file.\n"
        )
        print("\n".join(f"- {line}" for line in ignored))
    raise SystemExit(1 if problems else 0)
