"""`hone brief KIND STEP`: everything one sub-agent of /hone:development needs for one step, from the run's files.

The orchestrator sends a coder, a reviewer or the agent of a gate (lib/hone/gates.py) a few lines that name the step and
run this command; the sub-agent reads the brief instead of the plan and the requirements. The brief holds the rules of
its kind (briefs/*.md in the plugin), the parts of plans/implementation-plan.md and plans/requirements.md that the step
needs, the amendments and the cleanup items of plans/progress.md that apply to it, and, from plans/events.jsonl, what
the step's earlier sub-agents reported. A step that the plan arbiter added during the run comes from
plans/added-steps.md, since the plan itself never changes once it runs. Nothing of it passes through the orchestrator's
context, which a run pays for on every turn.

When the step's package names a coder or reviewer of its own, the brief also carries the project's additions to that
role's instructions, `.claude/hone/coder.md` or `.claude/hone/code-reviewer.md`: the plugin's agents read those files
themselves, a project's agent does not know them.

A coder continued for its fix round already holds its first brief: `--resumed` gives it only what may have changed
since. A review after a fix round gets the diff of the fix: each review brief records in plans/reviewed.json the git
tree of the step's package as its reviewer sees it, and the next review of the step diffs against that tree.

The run stages each approved step and commits nothing before its end, so a Done when that compares with HEAD also sees
the steps before it. When it names files that are staged already, the brief lists them and says how to judge the check.

The coders and reviewers of runs in other work trees share the system's temporary folder, and give their scripts the
same names: each brief gives a name of its own for a folder there, which the sub-agent makes.

A part the files do not have is left out with a note, never guessed: the brief fails only without a plan.
"""

import fnmatch
import json
import os
import posixpath
import re
import secrets
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from hone import archive, config, metrics, plandoc, repos

BRIEFS = archive.PLUGIN_ROOT / "briefs"
KINDS = ("implement", "fix", "review")  # and the status of a gate of the step's package (lib/hone/gates.py)

CODER_FIELDS = ("STATUS", "FILES CHANGED", "EXTRA FILES", "COLLATERAL", "CLEANUP", "DONE WHEN", "TESTS", "DEVIATIONS",
                "PLAN_DEFECT", "BLOCKER")  # fmt: skip
REVIEW_FIELDS = ("VERDICT", "BLOCKING", "CLEANUP", "FOUND", "NON_BLOCKING", "PLAN_PROBLEM", "CHECKED")
ANY = "*"  # every package, in cleanup_lines
WRITES_NOTHING = re.compile(r"\W*(?:(?:none|nothing)\b|$)", re.IGNORECASE)  # the Writes of a verification step
NEXT_FIELD = "|".join(re.escape(f) for f in dict.fromkeys(CODER_FIELDS + REVIEW_FIELDS))
# A note a sub-agent writes between a field's name and its colon: `DONE WHEN (all run after the last edit):`, or
# after a comma: `DONE WHEN, each a whole run after my last edit:`.
FIELD_NOTE = r"(?:[ \t]*\([^)\n]*\)|,[^:\n]*(?=:))?"
# Where a field's name ends: its colon, or the end of a line that holds the name alone (`DONE WHEN` without its colon).
FIELD_END = rf"{FIELD_NOTE}(?::|[ \t]*$)"
CODER_KINDS = metrics.CODER_KINDS
# The Writes line of an extra step's text: "Writes: a.py, b.py", in bold or as a list item too.
EXTRA_WRITES = re.compile(r"^[ \t]*(?:-[ \t]+)?(?:\*\*)?Writes:?(?:\*\*)?:?[ \t]*(.+)$", re.MULTILINE)
# A fenced code block, or a code span, which may run over a line break.
CODE = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```|`([^`]+)`", re.MULTILINE | re.DOTALL)
SHELL_OPERATOR = re.compile(r"[();<>|&]+")
STAGED_SHOWN = 10  # the staged files named per command; more are counted
# The project's additions to an agent's instructions (/hone:retro writes them), by the role of the brief's agent: the
# default agent of the role, which reads the file itself, and the file.
ADDITIONS = {
    "coder": (config.DEFAULT_CODER, "coder.md"),
    "reviewer": (config.DEFAULT_REVIEWER, "code-reviewer.md"),
}


# ---------------------------------------------------------------- the brief's Markdown


def render(selected):
    """Items in the order given, each table's header and each sub-heading (### and below) written once per run of
    items under it; the document's sections are named by the brief's own headings."""
    out, last_heading, last_header = [], None, None
    for item in selected:
        if item.heading.startswith("###") and item.heading != last_heading:
            out += ["", item.heading]
            last_heading, last_header = item.heading, None
        if item.header is not None and item.header is not last_header:
            out += ([""] if out and out[-1] else []) + item.header
        elif item.header is None and last_header is not None:
            out.append("")
        last_header = item.header
        out += item.lines
    return out


# ---------------------------------------------------------------- the run's files


def table_rows(lines, title):
    """The header and the rows of the table under the `## <title>` heading of progress.md."""
    start = next((i for i, line in enumerate(lines) if re.match(rf"##\s+{re.escape(title)}\s*$", line)), None)
    if start is None:
        return [], []
    table = []
    for line in lines[start + 1 :]:
        if line.startswith("#"):
            break
        if line.lstrip().startswith("|"):
            table.append(line)
    return table[:2], [row for row in table[2:] if any(plandoc.cells(row))]


def report_field(report, name):
    """One field of a sub-agent report (its text after `NAME:`, continuation lines included); "" when it lacks it. A
    note between the name and the colon, in parentheses or after a comma, is no part of the text; a name alone on its
    line, without its colon, still starts the field."""
    match = re.search(
        rf"^{re.escape(name)}{FIELD_END}(.*?)(?=^(?:{NEXT_FIELD}){FIELD_END}|\Z)", report, re.MULTILINE | re.DOTALL
    )
    return match.group(1).strip() if match else ""


def is_none(text):
    return not text or bool(re.match(r'"?none\b(?!\s+of\b)', text, re.IGNORECASE))


# ---------------------------------------------------------------- the step's package


def graph_rows(graph):
    """The rows of an execution graph as (step, cells by lowercased header) pairs, in order. GRAPH may hold several
    tables, as plans/added-steps.md does: each row is read by the header of its own table."""
    rows, header = [], None
    for line in graph:
        if not line.lstrip().startswith("|"):
            header = None
            continue
        if plandoc.SEPARATOR.match(line):
            continue
        cells = plandoc.cells(line)
        if header is None:
            header = [name.lower() for name in cells]
            continue
        if cells:
            rows.append((cells[0].strip("*` "), dict(zip(header, cells))))
    return rows


def row_skill(row):
    """The skill of a graph row's Agent / skill cell ("`coder-engine` / engine; review: …"), or None."""
    cell = next((value for name, value in row.items() if "skill" in name), "")
    match = re.search(r"/\s*`?([\w:.-]+)`?", cell)
    name = match.group(1) if match else None
    return None if name in (None, "none", "-") else name


def step_skill(graph, step):
    """The skill in the step's row of an execution graph, or None."""
    return next((row_skill(row) for name, row in graph_rows(graph) if name == step), None)


def load_packages(root):
    try:
        return config.load(root)["packages"]
    except config.ConfigError:
        return None


def step_package(packages, skill, writes, name):
    """The package of the step among PACKAGES of `hone config`: the one NAME names, else the one of its skill, else
    the one whose path its Writes name, else the only one; None when none of these decides."""
    if not packages:
        return None
    if name:
        return next((p for p in packages if p["name"] == name), None)
    by_skill = [p for p in packages if skill and p.get("skill") == skill]
    by_path = [p for p in packages if p["path"] not in (".", "") and p["path"].rstrip("/") + "/" in writes]
    for candidates in (by_skill, by_path, packages):
        if len(candidates) == 1:
            return candidates[0]
    return None


def row_package(packages, rows, step, seen=()):
    """The package of STEP by ROWS, the graph's rows by step. A step that writes nothing, a verification, has no path
    to go by, and no skill when its package has none: it belongs to the package of the steps it depends on. When those
    are of several packages, it is none of a package with a skill, since its row would name that skill."""
    row = rows.get(step, {})
    package = step_package(packages, row_skill(row), row.get("writes", ""), None)
    if package or not row or step in seen or not WRITES_NOTHING.match(row.get("writes", "")):
        return package
    before = [name for name in re.findall(r"[\w-]+", row.get("depends on", "")) if name in rows]
    found = [row_package(packages, rows, name, (*seen, step)) for name in before]
    if any(one != found[0] for one in found) and not row_skill(row):
        found = [one for one in found if not (one and one.get("skill"))]
    return found[0] if found and all(one == found[0] for one in found) else None


def last_step(packages, graph, package, left=()):
    """The step of PACKAGE that comes last in the plan's execution graph: the highest wave, then the last row, without
    the steps LEFT by the user. It carries the package's open cleanup items (development 2.8)."""
    last, last_key = None, None
    rows = graph_rows(graph)
    for order, (step, row) in enumerate(rows):
        owner = row_package(packages, dict(rows), step)
        if step in left or not owner or owner["name"] != package["name"]:
            continue
        try:
            wave = int(row.get("wave", "").strip("*` "))
        except ValueError:
            wave = 0
        if last_key is None or (wave, order) > last_key:
            last, last_key = step, (wave, order)
    return last


# ---------------------------------------------------------------- the brief


class Place:
    """Where the text of STEP of the run in PLANS stands, what it writes and the package it belongs to. EVENTS: the
    step's own; PACKAGES: those of `hone config`; PACKAGE_NAME: the package the caller names."""

    def __init__(self, plans, step, events, packages, package_name=None):
        self.plan = plandoc.read_lines(plans / "implementation-plan.md")
        self.block = plandoc.step_block(plandoc.h2_section(self.plan, 4) or self.plan, step)
        self.graph, self.source = plandoc.h2_section(self.plan, 3), "section 4 of the plan"
        if not self.block:
            added = plandoc.read_lines(plans / archive.ADDED_STEPS)
            self.block = plandoc.step_block(added, step)
            if self.block:
                self.graph, self.source = added, f"added during the run, in plans/{archive.ADDED_STEPS}"
        self.writes = plandoc.field(self.block, "Writes")
        # An extra step is in no plan: its text is in the orchestrator's message to its coder, logged with the event.
        self.extra = "" if self.block else next((e["step_text"] for e in reversed(events) if e.get("step_text")), "")
        if self.extra:
            self.writes = next((m.group(1) for m in [EXTRA_WRITES.search(self.extra)] if m), "")
        self.row = dict(graph_rows(self.graph)).get(step, {})
        self.skill = step_skill(self.graph, step)
        self.package = step_package(packages, self.skill, self.writes, package_name)
        if not self.package and not package_name:
            # An added step may follow the plan's.
            rows = [*graph_rows(plandoc.h2_section(self.plan, 3)), *graph_rows(self.graph)]
            self.package = row_package(packages, dict(rows), step)


def template(name, step, skill_sentence, package_path):
    text = (BRIEFS / f"{name}.md").read_text(encoding="utf-8").rstrip("\n")
    return text.replace("{ID}", step).replace("{SKILL}", skill_sentence).replace("{PACKAGE_PATH}", package_path)


def additions_section(root, package, role):
    """The project's additions for the agent of ROLE, when the step's package names an agent of its own for it. The
    plugin's agents read `.claude/hone/<file>` themselves, as their instructions say; a project's agent knows nothing
    of the file, so its brief carries it."""
    default, name = ADDITIONS[role]
    if not package or package.get(role, default) == default:
        return []
    try:
        text = (Path(root) / ".claude" / "hone" / name).read_text(encoding="utf-8")
    except OSError:
        return []
    if not text.strip():
        return []
    body = ["Follow them as part of these instructions.", "", *text.strip("\n").splitlines()]
    return section(f"The project's additions to your instructions (.claude/hone/{name})", body)


def section(title, body):
    body = body if isinstance(body, list) else body.splitlines()
    while body and not body[0].strip():
        body = body[1:]
    return ["", f"## {title}", "", *plandoc.trim(body)]


def temp_name(step):
    """A name no other sub-agent has, for the folder of the temporary files of the one that asked for the brief of STEP.

    Only a name: hone does not make the folder. The project's settings let `hone` run outside Claude Code's sandbox,
    where $TMPDIR is a folder that the sub-agent's own commands, inside the sandbox, cannot write to."""
    return f"hone-{re.sub(r'[^A-Za-z0-9-]', '-', step)}-{secrets.token_hex(4)}"


def temp_note(name):
    """The section that has a sub-agent make its folder NAME for temporary files; [] without a name."""
    if not name:
        return []
    # No ${TMPDIR:-/tmp}: Claude Code's permission check refuses a command with a variable in braces.
    make = f'mkdir -p "$TMPDIR/{name}" && echo "$TMPDIR/{name}"'
    how = (
        "Make it with this command before your first temporary file, with `/tmp` for `$TMPDIR` if that is empty. From"
        " then on write the full path it prints: `$TMPDIR` is another folder in a command that runs outside the"
        " sandbox."
    )
    why = (
        "Put your scripts, copies of files and logs there, not elsewhere in the system's temporary folder: other"
        " agents work in it at the same time and use the same names, so a file there can be overwritten before you use"
        " it, or be another agent's. Delete nothing outside your folder that you did not create."
    )
    return section("Your folder for temporary files", [how, "", f"    {make}", "", why])


def requested(events):
    """The reports among EVENTS, a step's, from its last review on that asked for changes: that review, and a gate that
    checked the step after it."""
    kinds = [event.get("kind") for event in events]
    since = len(kinds) - 1 - kinds[::-1].index("review") if "review" in kinds else len(kinds)
    return [
        event
        for event in events[since:]
        if (event.get("kind") == "review" or metrics.is_gate(event))
        and (event.get("head") or {}).get("VERDICT") == "CHANGES_REQUESTED"
    ]


def verdict_lines(event):
    verdict = (event.get("head") or {}).get("VERDICT") or "(no verdict logged)"
    blocking = report_field(event.get("report", ""), "BLOCKING") or "(the BLOCKING field of its report is empty)"
    return [f"VERDICT: {verdict}", f"BLOCKING: {blocking}"]


def gate_brief(gate, place, root, step, events, sections, temp):
    """The brief of the project's GATE for STEP: its rules, the SECTIONS of the plan and the run, what the coder did,
    and what the gate's last report on the step found, with the changes since."""
    out = [f"# Brief: gate {gate}, step {step}", ""]
    out += template("gate", step, "", "").replace("{GATE}", gate).splitlines()
    out += temp_note(temp) + sections
    coders = [e for e in events if e.get("kind") in CODER_KINDS]
    paths = [f"Writes of step {step} ({place.source}), as the amendments above change them:", place.writes or "none"]
    out += section("Paths to check", paths + ["", "Reported by the coder:", *(reported_files(coders) or ["none"])])
    out += coder_lines(coders)
    before = [e for e in events if e.get("kind") == gate]
    last, diff = changes_since(root, place.package, f"{step} {gate}", before)
    if last:
        again = (
            "Check that each of its BLOCKING issues is fixed, then what the changes below may have broken. What they do"
            " not touch passed before: you need not check it again."
        )
        out += section("This gate's last report on the step", [*verdict_lines(last), "", again])
        out += section("Changes since then", diff)
    return "\n".join(out + [""] + template("gate-reply", step, "", "").splitlines()) + "\n"


def reported_files(coders):
    """What the reports of CODERS, events, say under EXTRA FILES and COLLATERAL."""
    found = []
    for event in coders:
        for name in ("EXTRA FILES", "COLLATERAL"):
            value = report_field(event.get("report", ""), name)
            if not is_none(value):
                found.append(f"{name} ({event.get('kind')}): {value}")
    return found


def changes_since(root, package, key, reports):
    """The last of REPORTS, the earlier reports of the agent this brief is for, and the diff of PACKAGE since that agent
    saw it, as lines; (None, []) at its first one. KEY names the step, or the step and its gate, in reviewed.json."""
    # A package in a git submodule: git runs there, with paths relative to it (lib/hone/repos.py).
    sub, inside = repos.owner(root, package["path"]) if package else ("", ".")
    repo = Path(root) / sub if sub else Path(root)
    # A package's own path alone: with an exclusion beside it, `git add -A` skips untracked files.
    pathspec = [inside] if inside != "." or sub else [".", ":(exclude)plans"]
    base, now = review_trees(root, key, pathspec, len(reports), repo)
    if not base or not reports:
        return None, []
    # Paths in the diff stay relative to the main repository, as the plan and the reports write them.
    prefix = [f"--src-prefix=a/{sub}/", f"--dst-prefix=b/{sub}/"] if sub else []
    diff = archive.git("diff", *prefix, base, now, "--", *pathspec, cwd=repo)
    unchanged = ["None: the step's files are as the last report saw them."]
    return reports[-1], ["```diff", *diff.splitlines(), "```"] if diff else unchanged


def build(kind, step, root, package_name=None, resumed=False, temp=None):
    """The brief of KIND (implement, fix, review or the status of a gate) for STEP of the run in ROOT/plans, as text.
    RESUMED: a fix round for a coder that holds its first brief, which gets only the parts that may have changed since.
    TEMP: the name of the folder for the sub-agent's temporary files."""
    plans = Path(root) / "plans"
    plan = plandoc.read_lines(plans / "implementation-plan.md")
    if not plan:
        raise SystemExit(f"No plans/implementation-plan.md in {root}: there is no run to brief.")
    requirements = plandoc.read_lines(plans / "requirements.md")
    progress = plandoc.read_lines(plans / "progress.md")
    run_events = metrics.agent_reports(archive.read_events(plans / "events.jsonl"))
    events = [e for e in run_events if e.get("step") == step]

    packages = load_packages(root)
    place = Place(plans, step, events, packages, package_name)
    block, source, writes, extra, package = place.block, place.source, place.writes, place.extra, place.package
    skill = place.skill or (package or {}).get("skill")
    if skill:
        skill_sentence = f"{'Apply' if kind == 'review' else 'Load'} the {skill} skill."
    else:
        skill_sentence = "Apply the project's CLAUDE.md; the package has no skill."
    package_path = package["path"] if package else "the step's package directory"

    amendments_header, amendment_rows = table_rows(progress, "Amendments")
    names_step = re.compile(rf"\b{re.escape(step)}\b")
    amendments = [
        row for row in amendment_rows if len(plandoc.cells(row)) > 1 and names_step.search(plandoc.cells(row)[1])
    ]
    amendments_section = section(
        "Amendments in force for this step (plans/progress.md)",
        amendments_header + amendments if amendments else ["None."],
    )
    left = [
        row["Step"].strip("*` ")
        for row in metrics.table_with("\n".join(progress), "Step", "Wave", "Status")
        if re.match(r"\W*left\b", row["Status"], re.IGNORECASE)
    ]
    carries_package = package and last_step(packages, plandoc.h2_section(plan, 3), package, left) == step
    cleanup_table = table_rows(progress, "Cleanup")
    # In a project of one package every item is that package's, whatever name the orchestrator gave it.
    carried_for = (package["name"] if len(packages) > 1 else ANY) if carries_package else None
    # The orchestrator marks an item fixed when its coder says so, before the review that checks the fix.
    fixed = fixed_since_review(events) if kind == "review" else ()
    cleanup = cleanup_lines(*cleanup_table, step, carried_for, fixed)
    gaps = gap_reports(cleanup_lines(*cleanup_table, step, carried_for, fixed, found_in=True), run_events)
    cleanup_section = section("Cleanup items", (cleanup or ["None."]) + gaps)
    done_when = plandoc.field(block, "Done when") or extra
    head_checks = compared_with_head(done_when, amendments_header, amendments)
    staged_section = staged_note(root, head_checks, cleanup, own_work=kind == "review")
    coders = [e for e in events if e.get("kind") in CODER_KINDS]
    reported = reported_files(coders)

    # Its text comes from the orchestrator, which does not read the code: see briefs/extra-step.md.
    extra_rules = [] if block else ["", *template("extra-step", step, skill_sentence, package_path).splitlines()]

    if kind == "fix" and resumed:
        out = [f"# Brief: fix step {step}, continued", ""]
        out += template("fix-resumed", step, skill_sentence, package_path).splitlines() + extra_rules
        out += temp_note(temp)
        out += amendments_section + staged_section + cleanup_section
        out += section("Issues of the last review", last_review_issues(events))
        out += section("Files already reported under EXTRA FILES and COLLATERAL", reported or ["None."])
        return "\n".join(out) + "\n"

    sub, _ = repos.owner(root, package["path"]) if package else ("", ".")
    again, diff = None, []
    if kind == "review":
        again, diff = changes_since(root, package, step, [e for e in events if e.get("kind") == "review"])

    submodule_section = section("The package's git repository", submodule_note(sub, package["path"])) if sub else []
    # The plan and the requirements, as far as the step needs them.
    needs = submodule_section + section("The plan's header", plandoc.preamble(plan))
    if block:
        needs += section(f"Step {step} ({source})", block)
    elif extra:
        needs += section(
            f"Step {step} (an extra step: its text, as the orchestrator sent it to the step's coder)",
            extra.splitlines(),
        )
    else:
        needs += section(
            f"Step {step}",
            f"Step {step} is not in the plan: it is an extra step, and its Do, Writes and Done when are in the message "
            "that sent you here.",
        )
    contract = plandoc.h2_section(plan, 2)
    needs += section("Contract (section 2 of the plan)", contract[1:] if contract else ["The plan has no section 2."])

    known = plandoc.items(requirements)
    coverage = plandoc.items(plandoc.h2_section(plan, 6))
    decisions = plandoc.items(plandoc.h2_section(plan, 1))
    covered = [i for i in plandoc.ids_in(plandoc.field(block, "Covers"), ranges=True) if i in known or i in coverage]
    referred = []
    for ident in covered:
        for item in (known.get(ident), coverage.get(ident)):
            referred += plandoc.ids_in(item.text, ranges=True) if item else []
    needed = [known[i] for i in dict.fromkeys(covered + referred) if i in known]
    if requirements:
        needs += section(
            "Requirements the step covers, and the IDs they refer to (plans/requirements.md)",
            render(sorted(needed, key=lambda item: item.at)) or ["None found."],
        )
    rows = sorted((coverage[i] for i in covered if i in coverage), key=lambda item: item.at)
    needs += section(
        "What those ACs protect and do not cover (section 6 of the plan)", render(rows) if rows else ["None found."]
    )
    mentioned = "\n".join(block + [r.text for r in rows] + amendments)
    refs = sorted((decisions[i] for i in plandoc.ids_in(mentioned) if i in decisions), key=lambda item: item.at)
    needs += section(
        "Decisions the step refers to (section 1 of the plan)", render(refs) if refs else ["The step refers to none."]
    )

    if kind not in KINDS:
        return gate_brief(kind, place, root, step, events, needs + amendments_section, temp)

    out = [f"# Brief: {kind} step {step}", ""]
    out += template(kind, step, skill_sentence, package_path).splitlines() + extra_rules
    if again:
        out += [""] + template("review-again", step, skill_sentence, package_path).splitlines()
    out += temp_note(temp)
    out += additions_section(root, package, "reviewer" if kind == "review" else "coder")
    out += needs

    # What plans/progress.md holds for the step.
    out += amendments_section + staged_section + cleanup_section
    out += section("Collateral changes", template("collateral", step, skill_sentence, package_path).splitlines())

    # What the coder and the reviewer try, and what the step's sub-agents reported before.
    wrong_code = template("wrong-code", step, skill_sentence, package_path).splitlines()
    out += section("Wrong code to try", wrong_code)
    if kind == "fix":
        out += section("Issues of the last review", last_review_issues(events))
        out += section("Files already reported under EXTRA FILES and COLLATERAL", reported or ["None."])
    if kind == "review":
        paths = [f"Writes of step {step} ({source}), as the amendments above change them:", writes or "none"]
        paths += ["", "Reported by the coder:", *(reported or ["none"])]
        if cleanup:
            paths += ["", "The files of the cleanup items above."]
        out += section("Paths to review", paths)
        out += coder_lines(coders)
    if again:
        out += section("The last review", verdict_lines(again))
        for event in requested(events):
            if metrics.is_gate(event):
                asked = (
                    "The project's own check of the step asked for changes after that review. Check that each is made:"
                )
                out += section(f"The gate `{event['kind']}`, after that review", [asked, "", *verdict_lines(event)])
        out += section("Changes since the last review", diff)
    out += [""] + template("review-reply" if kind == "review" else "coder-reply", step, "", "").splitlines()
    return "\n".join(out) + "\n"


def head_diffs(text):
    """The `git diff … HEAD … -- <paths>` commands in the code of TEXT, each as (command, the folder of its `git -C` or
    "", its pathspecs). One inside `$(…)` is left out: it lists files for another command, and checks nothing."""
    commands = []
    for block, span in CODE.findall(text):
        commands += block.splitlines() if block else [" ".join(span.split())]
    found = []
    for command in commands:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        try:
            words = list(lexer)
        except ValueError:  # an unclosed quote: prose, or a command cut short
            continue
        for start, word in enumerate(words):
            if word != "git" or words[max(start - 2, 0) : start] == ["$", "("]:
                continue
            end = next((i for i in range(start, len(words)) if SHELL_OPERATOR.fullmatch(words[i])), len(words))
            args, folder = words[start + 1 : end], ""
            if args[:1] == ["-C"]:
                folder, args = "".join(args[1:2]), args[2:]
            if args[:1] != ["diff"] or "--" not in args:
                continue
            split = args.index("--")
            if "HEAD" in args[:split] and args[split + 1 :]:
                found.append((command.strip(), folder, args[split + 1 :]))
    return found


def compared_with_head(done_when, header, amendments):
    """The `git diff HEAD` commands of a step's DONE WHEN as its AMENDMENTS (table rows) leave it: without those an
    amendment replaces, with those it brings."""
    names = [name.lower() for name in plandoc.cells(header[0])] if header else []
    replaces, brings = (names.index(name) if name in names else i for i, name in ((2, "replaces"), (3, "with")))
    diffs = head_diffs(done_when)
    for row in map(plandoc.cells, amendments):
        if len(row) > max(replaces, brings):
            old, new = (head_diffs(row[i].replace("\\|", "|")) for i in (replaces, brings))
            diffs = [diff for diff in diffs if diff not in old] + new
    return list(dict.fromkeys((command, folder, tuple(paths)) for command, folder, paths in diffs))


def items_under(cleanup, folder, paths):
    """The IDs of the CLEANUP items (cleanup_lines) whose file lies under PATHS, the paths of a git command run in
    FOLDER."""
    paths = [posixpath.normpath(posixpath.join(folder, path)) for path in paths if not path.startswith(":")]
    found = []
    for name, file in (line.split(": ", 2)[:2] for line in cleanup):
        files = [posixpath.normpath(word) for word in re.findall(r"[\w./@+-]+", file)]
        if any(p in (".", f) or f.startswith(f"{p}/") or fnmatch.fnmatch(f, p) for p in paths for f in files):
            found.append(name)
    return found


def staged_note(root, diffs, cleanup=(), own_work=False):
    """The section on the DIFFS (compared_with_head) that name files which approved steps staged, a CLEANUP item of
    the brief changes or, with OWN_WORK, the step itself changed; [] when none does, as in most steps."""
    lines = []
    for command, folder, paths in diffs:
        cwd = Path(root) / folder
        if not cwd.is_dir():
            continue
        against = "HEAD" if own_work else "--cached"
        changed = repos.git("diff", against, "--name-only", "--", *paths, cwd=cwd).splitlines()
        more = [f"{len(changed) - STAGED_SHOWN} more"] if len(changed) > STAGED_SHOWN else []
        named = [", ".join(changed[:STAGED_SHOWN])] if changed else []
        items = [f"the file of {item}" for item in items_under(cleanup, folder, paths)]
        if named or items:
            lines.append(f"- `{command}`: {' and '.join(named + more + items)}")
    if not lines:
        return []
    why = (
        "The work of the approved steps is staged, not committed, so `git diff HEAD` shows it beside this step's. These"
        " commands of Done when name files that are changed already, or that a cleanup item of this brief changes:"
    )
    step_check = (
        "- A check of what this step itself leaves alone is run without `HEAD`: `git diff` then compares with the"
        " approved steps. Its DONE WHEN line gives the command as it was run. This is no plan defect."
    )
    run_check = (
        "- A check over the whole run keeps `HEAD`. It guards what the code does, so it passes although it shows these,"
        " which the DONE WHEN line names: a comment or docstring, an import line, a name that a step's Do or Removes"
        " replaces, a test case that a step added, and what a cleanup item asks for. Any other change that breaks it"
        " is a plan defect: code, data, a removed test, another expected value."
    )
    return section("Done when and the steps before this one", [why, "", *lines, "", step_check, run_check])


def submodule_note(sub, path):
    """What an agent needs to run git for a package that lives in the git submodule SUB."""
    where = (
        f"The package's path, {path}, lies in the git submodule {sub}, a repository of its own. Paths in the plan, the"
        " Writes and your report stay relative to the main repository, but git sees the package's files only from"
        f" inside {sub}: in the main repository, `git diff` shows {sub} as one changed entry, and `git ls-files"
        " --others` lists none of its new files."
    )
    how = (
        f"Run git for these files with `git -C {sub}` and paths relative to {sub}: `git -C {sub} diff`, `git -C {sub}"
        f" ls-files --others --exclude-standard`, `git -C {sub} diff HEAD -- <path in {sub}>`."
    )
    return [where, how]


def tree_of(root, pathspec):
    """The git tree of the work under PATHSPEC as it is on disk, tracked or not; "" outside a git repository. It is
    built in a copy of the index, so neither the index nor the work tree changes."""
    index = archive.git("rev-parse", "--git-path", "index", cwd=root)
    if not index:
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "index"
        if (Path(root) / index).exists():
            shutil.copyfile(Path(root) / index, copy)
        env = {**os.environ, "GIT_INDEX_FILE": str(copy)}
        for args in (("add", "-A", "--", *pathspec), ("write-tree",)):
            result = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, check=False)
            if result.returncode:
                return ""
    return result.stdout.strip()


def review_trees(root, step, pathspec, reviews, repo=None):
    """The tree the step's last review saw and the tree now, recorded as the one this review sees. REVIEWS is the
    number of the step's reviews logged so far: the brief of the same review run again keeps its base. REPO is the
    repository that owns the package (a git submodule's folder), ROOT by default; PATHSPEC is relative to it."""
    plans = Path(root) / "plans"
    path = plans / archive.REVIEWED
    sha = archive.plan_sha(plans)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    if state.get("plan_sha") != sha:
        state = {"plan_sha": sha, "steps": {}}
    now = tree_of(repo or root, pathspec)
    if not now:
        return None, None
    entry = state["steps"].get(step) or {}
    base = entry.get("base") if entry.get("reviews") == reviews else entry.get("tree")
    state["steps"][step] = {"reviews": reviews, "base": base, "tree": now}
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return base, now


def fixed_since_review(events):
    """The IDs of the cleanup items that the step's coder reported on since the step's last review, by its EVENTS."""
    kinds = [event.get("kind") for event in events]
    since = len(kinds) - kinds[::-1].index("review") if "review" in kinds else 0
    said = [report_field(e.get("report") or "", "CLEANUP") for e in events[since:] if e.get("kind") in CODER_KINDS]
    return {name for text in said if not is_none(text) for name in plandoc.ids_in(text, ranges=True)}


def cleanup_lines(header, rows, step, package, fixed=(), found_in=False):
    """The open cleanup items the step carries, as "CL-<n>: <file>: <change>": those found in the step, and, when
    PACKAGE is set (the step is that package's last), every open item of the package (development 2.8). Also the items
    marked fixed whose IDs are in FIXED. With FOUND_IN, the "Found in" cells of those that are gaps in the tests
    instead. PACKAGE is ANY in a project of one package."""
    names = [name.lower() for name in plandoc.cells(header[0])] if header else []

    def at(name, default):
        return names.index(name) if name in names else default

    package_at, found_at, file_at, change_at, status_at = (
        at("package", 1), at("found in", 2), at("file", 3), at("change", 4), at("status", 5)
    )  # fmt: skip
    names_step = re.compile(rf"\b{re.escape(step)}\b")
    lines = []
    for row in map(plandoc.cells, rows):
        if len(row) <= max(package_at, found_at, file_at, change_at, status_at):
            continue
        status = row[status_at].strip("*` ").lower()
        carried = names_step.search(row[found_at]) or package in (ANY, row[package_at].strip("*` "))
        if (status == "open" and carried) or (status == "fixed" and row[0].strip("*` ") in fixed):
            if not found_in:
                lines.append(f"{row[0]}: {row[file_at]}: {row[change_at]}")
            elif is_test_gap(row[change_at]):
                lines.append(row[found_at])
    return lines


def is_test_gap(change):
    """Whether CHANGE, a cleanup item's Change cell, is a gap in the tests of correct code, not text that is wrong."""
    return bool(re.match(r"\W*tests:", change, re.IGNORECASE))


def gap_reports(found_in, events):
    """What the reviews of the steps in FOUND_IN, "Found in" cells, said about the gaps in the tests: the table holds
    the orchestrator's short form, and the coder needs the wrong code that passes and the test to add."""
    steps = list(dict.fromkeys(step for cell in found_in for step in re.findall(r"\b[A-Z]+\d+\b", cell)))
    lines = []
    for event in events:
        said = report_field(event.get("report") or "", "CLEANUP") if event.get("kind") == "review" else ""
        if event.get("step") in steps and re.search(r"\btests:", said, re.IGNORECASE):
            lines += ["", f"The review of step {event['step']} on them:", "", *said.splitlines()]
    return lines


def last_review_issues(events):
    """The BLOCKING list of the step's last review, or of a gate that checked it after the review, when that is the
    step's newest report and asked for changes."""
    reports = [e for e in events if e.get("kind") != "arbitration"]
    last = reports[-1] if reports else None
    if not last or last not in requested(events):
        return ["None: the changes requested are all in the message that sent you here."]
    issues = [report_field(last.get("report", ""), "BLOCKING") or "(the review's BLOCKING field is empty)"]
    if metrics.is_gate(last):
        issues = [f"From the project's gate `{last['kind']}`, which checked the step after its review:", "", *issues]
    if last.get("report_truncated"):
        issues.append("(The log cut this review's report short; the message that sent you here has the rest.)")
    return issues


def coder_lines(coders):
    if not coders:
        return section("The coder's report", ["No coder report of this step is in plans/events.jsonl."])
    report = coders[-1].get("report", "")
    out = []
    for name in ("DONE WHEN", "TESTS"):
        out += section(f"The coder's {name} lines", report_field(report, name) or "(not in the logged report)")
    if coders[-1].get("report_truncated"):
        out += ["", "(The log cut the coder's report short: a line missing above is not a line the coder left out.)"]
    return out


def cmd_brief(args):
    if args.resumed and args.kind != "fix":
        raise SystemExit("--resumed is for a fix round only: a coder continued with SendMessage.")
    root = archive.worktree_root()
    statuses = config.gate_statuses(root)
    if args.kind not in (*KINDS, *statuses):
        raise SystemExit(f"{args.kind!r} is no kind of brief: {', '.join((*KINDS, *statuses))}.")
    print(build(args.kind, args.step, root, args.package, args.resumed, temp_name(args.step)), end="")
