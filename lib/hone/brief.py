"""`hone brief KIND STEP`: everything one sub-agent of /hone:development needs for one step, from the run's files.

The orchestrator sends a coder or reviewer a few lines that name the step and run this command; the sub-agent reads
the brief instead of the plan and the requirements. The brief holds the rules of its kind (briefs/*.md in the plugin),
the parts of plans/implementation-plan.md and plans/requirements.md that the step needs, the amendments and the cleanup
items of plans/progress.md that apply to it, and, from plans/events.jsonl, what the step's earlier sub-agents
reported. Nothing of it passes through the orchestrator's context, which a run pays for on every turn.

A coder continued for its fix round already holds its first brief: `--resumed` gives it only what may have changed
since. A review after a fix round gets the diff of the fix: each review brief records in plans/reviewed.json the git
tree of the step's package as its reviewer sees it, and the next review of the step diffs against that tree.

A part the files do not have is left out with a note, never guessed: the brief fails only without a plan.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from hone import archive, config

BRIEFS = archive.PLUGIN_ROOT / "briefs"
KINDS = ("implement", "fix", "review")

ID = r"[A-Z][A-Z0-9]*-\d+(?:\.\d+)?"  # REQ-1, AC-12, P-001, D-3, AM-1.2
ANY_ID = re.compile(rf"\b{ID}\b")
ID_RANGE = re.compile(r"\b([A-Z][A-Z0-9]*)-(\d+)\s*(?:to|–|—|\.\.)\s*\1-(\d+)\b")  # "AC-1 to AC-7"
TABLE_ID = re.compile(rf"^[*`]*({ID})(?![\w.-])")
LIST_ID = re.compile(rf"^(\s*)[-*]\s+[*`]*({ID})[*`]*\s*[:.—–-]")
SEPARATOR = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
HEADING_ID = re.compile(rf"^(#+)\s+[*`]*({ID})[*`]*\s*[:.—–-]")

CODER_FIELDS = ("STATUS", "FILES CHANGED", "EXTRA FILES", "COLLATERAL", "CLEANUP", "DONE WHEN", "TESTS", "DEVIATIONS",
                "PLAN_DEFECT", "BLOCKER")  # fmt: skip
REVIEW_FIELDS = ("VERDICT", "BLOCKING", "CLEANUP", "FOUND", "NON_BLOCKING", "PLAN_PROBLEM", "CHECKED")
NEXT_FIELD = "|".join(re.escape(f) for f in dict.fromkeys(CODER_FIELDS + REVIEW_FIELDS))
CODER_KINDS = ("implement", "fix")


# ---------------------------------------------------------------- Markdown


def cells(line):
    """The cells of a Markdown table row; an escaped pipe stays in its cell."""
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def h2_section(lines, number):
    """The lines of the `## <number>. …` section, its heading included; [] when the document has none."""
    start = next((i for i, line in enumerate(lines) if re.match(rf"##\s+{number}\.\s", line)), None)
    if start is None:
        return []
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return trim(lines[start:end])


def preamble(lines):
    """The plan's title and header lines, before its first section."""
    end = next((i for i, line in enumerate(lines) if line.startswith("## ")), len(lines))
    return trim(lines[:end])


def trim(lines):
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def step_block(lines, step):
    """The `### <step>: …` block of the plan, up to the next heading of its level or above; [] when it has none."""
    head = re.compile(rf"###\s+[*`]*{re.escape(step)}[*`]*\s*[:.—–-]")
    start = next((i for i, line in enumerate(lines) if head.match(line)), None)
    if start is None:
        return []
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"#{1,3}\s", lines[i])), len(lines))
    return trim(lines[start:end])


def field(block, name):
    """The `- **<name>:** …` field of a step, with its continuation lines; "" when the step has none."""
    for i, line in enumerate(block):
        if re.match(rf"\s*-\s+\*\*{re.escape(name)}:?\*\*", line):
            end = next((j for j in range(i + 1, len(block)) if re.match(r"\s*-\s+\*\*\w", block[j])), len(block))
            return "\n".join(trim(block[i:end]))
    return ""


def ids_in(text, ranges=False):
    """The IDs a text names, in order; with RANGES, "AC-1 to AC-3" names AC-1, AC-2 and AC-3."""
    found = ANY_ID.findall(text)
    if ranges:
        for prefix, first, last in ID_RANGE.findall(text):
            found += [f"{prefix}-{n}" for n in range(int(first), int(last) + 1)]
    return list(dict.fromkeys(found))


class Item:
    """Something a document defines under an ID: a table row, a list item or a heading's section."""

    def __init__(self, ident, at, heading, header, lines):
        self.id, self.at, self.heading, self.header, self.lines = ident, at, heading, header, lines

    @property
    def text(self):
        return "\n".join(self.lines)


def items(lines):
    """Every item the lines define, by ID; the first definition of an ID wins."""
    found, heading, header = {}, "", None
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            heading = line
            match = HEADING_ID.match(line)
            if match:
                level = len(match.group(1))
                end = next(
                    (j for j in range(i + 1, len(lines)) if re.match(rf"#{{1,{level}}}\s", lines[j])), len(lines)
                )
                found.setdefault(match.group(2), Item(match.group(2), i, "", None, trim(lines[i:end])))
            i += 1
            continue
        if line.lstrip().startswith("|"):
            if i == 0 or not lines[i - 1].lstrip().startswith("|"):
                header = lines[i : i + 2]  # the header row and its separator
            elif not SEPARATOR.match(line):
                row = cells(line)
                match = TABLE_ID.match(row[0]) if row else None
                if match:
                    found.setdefault(match.group(1), Item(match.group(1), i, heading, header, [line]))
            i += 1
            continue
        match = LIST_ID.match(line)
        if match:
            indent = len(match.group(1))
            end = i + 1
            while end < len(lines) and lines[end].strip() and len(lines[end]) - len(lines[end].lstrip()) > indent:
                end += 1
            found.setdefault(match.group(2), Item(match.group(2), i, heading, None, lines[i:end]))
            i = end
            continue
        i += 1
    return found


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


def read_lines(path):
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []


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
    return table[:2], [row for row in table[2:] if any(cells(row))]


def report_field(report, name):
    """One field of a sub-agent report (its text after `NAME:`, continuation lines included); "" when it lacks it."""
    match = re.search(rf"^{re.escape(name)}:(.*?)(?=^(?:{NEXT_FIELD}):|\Z)", report, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else ""


def is_none(text):
    return not text or bool(re.match(r'"?none\b(?!\s+of\b)', text, re.IGNORECASE))


# ---------------------------------------------------------------- the step's package


def step_skill(plan, step):
    """The skill in the step's row of the execution graph ("`coder-engine` / engine; review: …"), or None."""
    graph = h2_section(plan, 3)
    header = next((cells(line) for line in graph if line.lstrip().startswith("|")), [])
    column = next((i for i, name in enumerate(header) if "skill" in name.lower()), None)
    for line in graph:
        row = cells(line) if line.lstrip().startswith("|") else []
        if column is not None and len(row) > column and row[0].strip("*` ") == step:
            match = re.search(r"/\s*`?([\w:.-]+)`?", row[column])
            name = match.group(1) if match else None
            return None if name in (None, "none", "-") else name
    return None


def step_package(root, skill, writes, name):
    """The package of the step in `hone config`: the one NAME names, else the one of its skill, else the one whose
    path its Writes name, else the only one; None when none of these decides."""
    try:
        packages = config.load(root)["packages"]
    except config.ConfigError:
        return None
    if name:
        return next((p for p in packages if p["name"] == name), None)
    by_skill = [p for p in packages if skill and p.get("skill") == skill]
    by_path = [p for p in packages if p["path"] not in (".", "") and p["path"].rstrip("/") + "/" in writes]
    for candidates in (by_skill, by_path, packages):
        if len(candidates) == 1:
            return candidates[0]
    return None


# ---------------------------------------------------------------- the brief


def template(name, step, skill_sentence, package_path):
    text = (BRIEFS / f"{name}.md").read_text(encoding="utf-8").rstrip("\n")
    return text.replace("{ID}", step).replace("{SKILL}", skill_sentence).replace("{PACKAGE_PATH}", package_path)


def section(title, body):
    body = body if isinstance(body, list) else body.splitlines()
    while body and not body[0].strip():
        body = body[1:]
    return ["", f"## {title}", "", *trim(body)]


def build(kind, step, root, cleanup=(), package_name=None, resumed=False):
    """The brief of KIND (implement, fix or review) for STEP of the run in ROOT/plans, as text. RESUMED: a fix round
    for a coder that holds its first brief, which gets only the parts that may have changed since."""
    plans = Path(root) / "plans"
    plan = read_lines(plans / "implementation-plan.md")
    if not plan:
        raise SystemExit(f"No plans/implementation-plan.md in {root}: there is no run to brief.")
    requirements = read_lines(plans / "requirements.md")
    progress = read_lines(plans / "progress.md")
    events = [e for e in archive.agent_reports(archive.read_events(plans / "events.jsonl")) if e.get("step") == step]

    block = step_block(h2_section(plan, 4) or plan, step)
    writes = field(block, "Writes")
    skill = step_skill(plan, step)
    package = step_package(root, skill, writes, package_name)
    skill = skill or (package or {}).get("skill")
    if skill:
        skill_sentence = f"{'Apply' if kind == 'review' else 'Load'} the {skill} skill."
    else:
        skill_sentence = "Apply the project's CLAUDE.md; the package has no skill."
    package_path = package["path"] if package else "the step's package directory"

    amendments_header, amendment_rows = table_rows(progress, "Amendments")
    names_step = re.compile(rf"\b{re.escape(step)}\b")
    amendments = [row for row in amendment_rows if len(cells(row)) > 1 and names_step.search(cells(row)[1])]
    amendments_section = section(
        "Amendments in force for this step (plans/progress.md)",
        amendments_header + amendments if amendments else ["None."],
    )
    cleanup_header, cleanup_rows = table_rows(progress, "Cleanup")
    cleanup_section = section("Cleanup items", cleanup_lines(cleanup, cleanup_header, cleanup_rows))
    coders = [e for e in events if e.get("kind") in CODER_KINDS]
    reported = []
    for event in coders:
        for name in ("EXTRA FILES", "COLLATERAL"):
            value = report_field(event.get("report", ""), name)
            if not is_none(value):
                reported.append(f"{name} ({event.get('kind')}): {value}")

    if kind == "fix" and resumed:
        out = [f"# Brief: fix step {step}, continued", ""]
        out += template("fix-resumed", step, skill_sentence, package_path).splitlines()
        out += amendments_section + cleanup_section
        out += section("Issues of the last review", last_review_issues(events))
        out += section("Files already reported under EXTRA FILES and COLLATERAL", reported or ["None."])
        return "\n".join(out) + "\n"

    again = None
    if kind == "review":
        # A package's own path alone: with an exclusion beside it, `git add -A` skips untracked files.
        inside = os.path.normpath(package["path"]) if package else "."
        pathspec = [inside] if inside != "." else [".", ":(exclude)plans"]
        reviews = [e for e in events if e.get("kind") == "review"]
        base, now = review_trees(root, step, pathspec, len(reviews))
        if base and reviews:
            again = (reviews[-1], archive.git("diff", base, now, "--", *pathspec, cwd=root))

    out = [f"# Brief: {kind} step {step}", ""]
    out += template(kind, step, skill_sentence, package_path).splitlines()
    if again:
        out += [""] + template("review-again", step, skill_sentence, package_path).splitlines()

    # The plan and the requirements, as far as the step needs them.
    out += section("The plan's header", preamble(plan))
    if block:
        out += section(f"Step {step} (section 4 of the plan)", block)
    else:
        out += section(
            f"Step {step}",
            f"Step {step} is not in the plan: it is an extra step, and its Do, Writes and Done when are in the message "
            "that sent you here.",
        )
    contract = h2_section(plan, 2)
    out += section("Contract (section 2 of the plan)", contract[1:] if contract else ["The plan has no section 2."])

    known = items(requirements)
    coverage = items(h2_section(plan, 6))
    decisions = items(h2_section(plan, 1))
    covered = [i for i in ids_in(field(block, "Covers"), ranges=True) if i in known or i in coverage]
    referred = []
    for ident in covered:
        for item in (known.get(ident), coverage.get(ident)):
            referred += ids_in(item.text, ranges=True) if item else []
    needed = [known[i] for i in dict.fromkeys(covered + referred) if i in known]
    if requirements:
        out += section(
            "Requirements the step covers, and the IDs they refer to (plans/requirements.md)",
            render(sorted(needed, key=lambda item: item.at)) or ["None found."],
        )
    rows = sorted((coverage[i] for i in covered if i in coverage), key=lambda item: item.at)
    out += section(
        "What those ACs protect and do not cover (section 6 of the plan)", render(rows) if rows else ["None found."]
    )
    mentioned = "\n".join(block + [r.text for r in rows] + amendments)
    refs = sorted((decisions[i] for i in ids_in(mentioned) if i in decisions), key=lambda item: item.at)
    out += section(
        "Decisions the step refers to (section 1 of the plan)", render(refs) if refs else ["The step refers to none."]
    )

    # What plans/progress.md holds for the step.
    out += amendments_section + cleanup_section
    out += section("Collateral changes", template("collateral", step, skill_sentence, package_path).splitlines())

    # What the step's sub-agents reported before.
    if kind == "fix":
        out += section("Issues of the last review", last_review_issues(events))
        out += section("Files already reported under EXTRA FILES and COLLATERAL", reported or ["None."])
    if kind == "review":
        paths = [f"Writes of step {step} (section 4), as the amendments above change them:", writes or "none"]
        paths += ["", "Reported by the coder:", *(reported or ["none"])]
        if cleanup:
            paths += ["", "The files of the cleanup items above."]
        out += section("Paths to review", paths)
        out += coder_lines(coders)
    if again:
        review, diff = again
        verdict = (review.get("head") or {}).get("VERDICT") or "(no verdict logged)"
        blocking = report_field(review.get("report", ""), "BLOCKING") or "(the review's BLOCKING field is empty)"
        out += section("The last review", [f"VERDICT: {verdict}", f"BLOCKING: {blocking}"])
        unchanged = ["None: the step's files are as the last review saw them."]
        out += section("Changes since the last review", ["```diff", *diff.splitlines(), "```"] if diff else unchanged)
    out += [""] + template("review-reply" if kind == "review" else "coder-reply", step, "", "").splitlines()
    return "\n".join(out) + "\n"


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
            result = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True)
            if result.returncode:
                return ""
    return result.stdout.strip()


def review_trees(root, step, pathspec, reviews):
    """The tree the step's last review saw and the tree now, recorded as the one this review sees. REVIEWS is the
    number of the step's reviews logged so far: the brief of the same review run again keeps its base."""
    plans = Path(root) / "plans"
    path = plans / archive.REVIEWED
    sha = archive.plan_sha(plans)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    if state.get("plan_sha") != sha:
        state = {"plan_sha": sha, "steps": {}}
    now = tree_of(root, pathspec)
    if not now:
        return None, None
    entry = state["steps"].get(step) or {}
    base = entry.get("base") if entry.get("reviews") == reviews else entry.get("tree")
    state["steps"][step] = {"reviews": reviews, "base": base, "tree": now}
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return base, now


def cleanup_lines(wanted, header, rows):
    """The cleanup items the orchestrator sends, as "CL-<n>: <file>: <change>"."""
    wanted = [i for part in wanted for i in re.split(r"[,\s]+", part) if i]
    if not wanted:
        return ["None."]
    names = [name.lower() for name in cells(header[0])] if header else []
    file_at = names.index("file") if "file" in names else 3
    change_at = names.index("change") if "change" in names else 4
    by_id = {cells(row)[0]: cells(row) for row in rows if cells(row)}
    lines = []
    for ident in wanted:
        row = by_id.get(ident)
        if row and len(row) > max(file_at, change_at):
            lines.append(f"{ident}: {row[file_at]}: {row[change_at]}")
        else:
            lines.append(f"{ident}: not in the Cleanup table of plans/progress.md.")
    return lines


def last_review_issues(events):
    """The BLOCKING list of the step's last review, when it is the step's newest report and asked for changes."""
    reports = [e for e in events if e.get("kind") in CODER_KINDS + ("review",)]
    last = reports[-1] if reports else None
    if not last or last.get("kind") != "review" or (last.get("head") or {}).get("VERDICT") != "CHANGES_REQUESTED":
        return ["None: the changes requested are all in the message that sent you here."]
    issues = [report_field(last.get("report", ""), "BLOCKING") or "(the review's BLOCKING field is empty)"]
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
    print(build(args.kind, args.step, archive.worktree_root(), args.cleanup or (), args.package, args.resumed), end="")
