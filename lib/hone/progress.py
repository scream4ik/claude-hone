"""The tables of plans/progress.md, checked against the format that `hone progress` writes (lib/hone/record.py).

hone reads the tables by column: `hone brief` takes the amendments in force and a step's open cleanup items from them.
In a file edited by hand, a row with a cell too many has its Status in the wrong column, and an item in the wrong table
is not where the brief looks: either drops out of the brief without a word. A stop the user answered keeps no record of
the answer when its Resolution stays empty. `hone progress` prints what `problems` finds and the `reminders` with every
change it makes; hooks/check_progress.py does it after an edit of the file by hand. `hone finish` prints the Found
table with `found_lines`.

Standard library only.
"""

import re

from hone import archive, brief, config, metrics, plandoc

STEP_STATUS = ("pending", "coding", "review", "arbitration", "done", "blocked", "left")
# The tables under these headings: the IDs of their rows and, for an item table, the statuses of an item.
TITLED = {
    "Amendments": (re.compile(r"AM-\d+(?:\.\d+)?"), "AM-<n>", None),
    "Cleanup": (re.compile(r"CL-\d+"), "CL-<n>", ("open", "fixed", "left")),
    "Found": (re.compile(r"F-\d+"), "F-<n>", ("open", "fixed", "left")),
}
HEADING = re.compile(r"#+\s+(.*?)\s*$")
# A stop's Resolution while the user has not answered: empty, or one of these words first.
UNANSWERED = ("", "open", "pending", "waiting")
EXTRA_STEP = re.compile(r"X\d+")
STEP_NAME = re.compile(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*[a-z]?(?![\w-])")  # S1, S01, E14b, ENG-1, EV, V-API
STEP_HEAD = re.compile(rf"###\s+[*`]*({STEP_NAME.pattern})[*`]*\s*[:.—–-]")
# The Wave of an extra step: the round of found items it belongs to, or the user's request (development 3, step 7).
ROUND = re.compile(r"R(\d+)")
MAX_ROUNDS = 3
# A cleanup item in a coder's CLEANUP field, with what the coder says of it: "CL-1: fixed", "CL-2 not fixed: …".
CLEANUP_ANSWER = re.compile(r"\b(CL-\d+)\W{1,4}(not\s+)?fixed\b", re.IGNORECASE)

# What a Problem cell starts with: the reviewer's label and severity, "Defect: MEDIUM. ".
LABEL = re.compile(r"(?:\W*\b(?:defect|tidy|high|medium|low)\b\W*?[:.,]\W*?)+\s", re.IGNORECASE)
# Where a sentence ends: not after "e.g." or "i.e.", which a name or code in backticks often follows.
SENTENCE_END = re.compile(r"(?<=[.?!])(?<!\b[Ee]\.g\.)(?<!\b[Ii]\.e\.)\s+(?=[A-Z`\"'])")


# What `reminders` says.
REMINDER = (
    "hone: every step is done or left and `found_items` is `fix`: close the open found items before the report, and ask"
    " the user about none of them (Finish, step 2)."
)
TIDY = " Tidy items get no step. Mark them `left: tidy`: {items}."
DEFECTS = (
    " Round {round} of {rounds}: fix as extra steps, with `R{round}` as their Wave{split}: {items}. An item with no"
    " plain fix (several and none preferred, a question, or one that may change a requirement, the contract or a"
    " decision) goes to `hone:plan-arbiter` first, all such items in one message. A visual or behaviour change, or a"
    " fix the item calls unchecked, is still a plain fix."
)
ONE_PER_PACKAGE = ", one step for all the items of a package"
FIXED = " First mark `fixed`, without a step, what a done extra step was sent to fix: {items}."
CHAINED = (
    " Round {round} of {rounds}: send to `hone:plan-arbiter` first, plain fix or not, because a defect in the same file"
    " is already fixed: {items}. What it says to fix becomes an extra step with `R{round}` as its Wave."
)
NO_MORE_ROUNDS = (
    " The {rounds} rounds of extra steps are over: start no other. Mark `left: found after the last round`: {items}."
)
CLOSED = (
    "hone: every step is done or left and no found item is open. The ones left are closed too: {items}. `hone finish`"
    " prints the found items for the user, each with its reason: leave them out of your report, and add no question,"
    " decision or offer about them to its lines (Finish, steps 3 and 4)."
)
ASK = (
    "hone: every step is done or left and these found items are open: {items}. Ask the user which to fix now. Once"
    " they have answered, none stays open: `fixed` when its extra step is done, `left` for the others (Finish, step 7)."
)
CLEANED = (
    "hone: a coder fixed these cleanup items and the review of its step approved, but the Cleanup table still has them"
    " `open`: {items}. Mark them `fixed` (2.5)."
)


def bare(cell):
    return cell.strip("*` ")


def is_tidy(problem):
    return bare(problem).lower().startswith("tidy:")


def status_of(cell):
    """The status a Status cell gives, by its first word: "done (S3 also)" is done."""
    match = re.match(r"[a-z]+", bare(cell).lower())
    return match.group() if match else ""


def tables(lines):
    """Each table in LINES as (the heading above it, or "", the number of its first line, its lines)."""
    found, heading, block, start = [], "", [], 0
    for number, line in enumerate([*lines, ""], 1):
        if line.lstrip().startswith("|"):
            if not block:
                start = number
            block.append(line)
            continue
        if block:
            found.append((heading, start, block))
            block = []
        match = HEADING.match(line)
        if match:
            heading = match.group(1)
    return found


def planned_steps(plans):
    """The steps of the plan in PLANS, in order, each with its wave: those of its execution graph or, in a plan without
    one, of its `### <ID>:` headings, one after another."""
    plan = plandoc.read_lines(plans / "implementation-plan.md")
    steps = {}
    for name, row in brief.graph_rows(plandoc.h2_section(plan, 3)):
        match = STEP_NAME.match(name)
        if match and "step" in row:
            steps.setdefault(match.group(), bare(row.get("wave", "")))
    if not steps:
        heads = filter(None, map(STEP_HEAD.match, plandoc.h2_section(plan, 4) or plan))
        for number, step in enumerate(dict.fromkeys(match.group(1) for match in heads), 1):
            steps[step] = str(number)
    return steps


def problems(text, planned=(), gates=()):
    """What in TEXT, a plans/progress.md, hone would misread: rows cut off from their table's header, a row with more
    cells than its header or too few to reach its Status, an ID in another table than its own, a status the format
    does not have, a step with two rows, an extra step whose Wave names no round, and a stop left unanswered once its
    step is no longer `blocked`. PLANNED: the plan's own steps, whose IDs may look like an extra step's. GATES: the
    statuses of the project's gates, which a step may have too. One line each; an empty list when the tables are
    right."""
    found, step_status, stops = [], {}, []
    for heading, start, block in tables(text.splitlines()):
        if len(block) < 2 or not plandoc.SEPARATOR.match(block[1]):
            keys = ", ".join(bare(plandoc.cells(line)[0]) for line in block if plandoc.cells(line))
            found.append(
                f"line {start} ({keys}): rows without their table's header and separator line above them. Join them"
                " to their table: no blank line or text between the rows of one table."
            )
            continue
        header = [bare(cell).lower() for cell in plandoc.cells(block[0])]
        steps_table = header[:2] == ["step", "wave"]
        steps = {}
        for number, line in enumerate(block[1:], start + 1):
            row = plandoc.cells(line)
            if plandoc.SEPARATOR.match(line) or not any(row):
                continue
            key = bare(row[0])
            if steps_table:
                steps.setdefault(key, []).append(number)
            if heading == "Stops" and len(row) == len(header):
                stops.append((number, key, status_of(row[-1]) if bare(row[-1]) else ""))
            if len(row) > len(header):
                found.append(
                    f"line {number} ({key}): {len(row)} cells, its header has {len(header)}. Keep every note in the"
                    " last cell, and write a | outside code as \\|."
                )
                continue
            if "status" in header and header.index("status") >= len(row):
                found.append(f"line {number} ({key}): {len(row)} cells, its header has {len(header)}: no Status.")
                continue
            status = status_of(dict(zip(header, row)).get("status", ""))
            if steps_table:
                step_status[key] = status
                if status not in (*STEP_STATUS, *gates):
                    found.append(f"line {number} ({key}): status is none of {', '.join((*STEP_STATUS, *gates))}.")
                wave = bare(dict(zip(header, row)).get("wave", ""))
                if EXTRA_STEP.fullmatch(key) and key not in planned and wave != "user" and not ROUND.fullmatch(wave):
                    found.append(
                        f"line {number} ({key}): the Wave of an extra step is `R<n>`, its round of found items, or"
                        " `user`, a change the user asked for (Finish, step 7)."
                    )
            elif heading in TITLED:
                pattern, shape, statuses = TITLED[heading]
                if not pattern.fullmatch(key):
                    home = next((title for title, (other, _, _) in TITLED.items() if other.fullmatch(key)), None)
                    where = f"; move it to {home}" if home else ""
                    found.append(f"line {number}: {key} is in {heading}, whose rows are {shape}{where}.")
                elif statuses and status not in statuses:
                    found.append(f"line {number} ({key}): status is none of {', '.join(statuses)}.")
        for key, numbers in steps.items():
            if len(numbers) > 1:
                found.append(f"lines {', '.join(map(str, numbers))}: {key} has {len(numbers)} rows; keep one per step.")
    for number, key, resolution in stops:
        if resolution in UNANSWERED and step_status.get(key, "blocked") != "blocked":
            found.append(
                f"line {number} ({key}): the stop has no answer in Resolution, but {key} is {step_status[key]}. Record"
                f" the user's answer: `ANSWER: {key} | <the answer>` (Stop, step 2)."
            )
    return found


def open_items(text, title):
    """The IDs of the rows of TEXT's table under the heading TITLE whose Status is `open`."""
    ids = []
    for heading, _, block in tables(text.splitlines()):
        header = [bare(cell).lower() for cell in plandoc.cells(block[0])]
        if heading != title or "status" not in header:
            continue
        rows = [plandoc.cells(line) for line in block[1:] if not plandoc.SEPARATOR.match(line)]
        column = header.index("status")
        ids += [bare(row[0]) for row in rows if len(row) > column and status_of(row[column]) == "open"]
    return ids


def open_test_gaps(text):
    """The IDs of the open cleanup items of TEXT that are gaps in the tests: a run is not done before they are closed."""
    rows = metrics.table_with(text, "File", "Change", "Status")
    return [
        bare(row.get("ID", ""))
        for row in rows
        if status_of(row["Status"]) == "open" and brief.is_test_gap(row["Change"])
    ]


def fixed_cleanup(events):
    """The cleanup items that a coder in EVENTS, a run's events.jsonl, reported as fixed and a later review of its step
    approved. The last answer about an item counts."""
    claimed, approved = {}, set()
    for event in metrics.agent_reports(events):
        step, report = event.get("step"), event.get("report") or ""
        if event.get("kind") in brief.CODER_KINDS:
            for item, negated in CLEANUP_ANSWER.findall(brief.report_field(report, "CLEANUP")):
                approved.discard(item)
                claimed.setdefault(step, {})[item] = not negated
        elif event.get("kind") == "review" and (event.get("head") or {}).get("VERDICT") == "APPROVED":
            approved |= {item for item, fixed in claimed.pop(step, {}).items() if fixed}
    return approved


def found_at_finish(text):
    """The found items of TEXT, a plans/progress.md, once every step in it is `done` or `left`, extra steps included, as
    (the open ones labelled "Tidy:", the other open ones, the round of extra steps that would fix those, from 1, the
    ones left that are not tidying). No items before."""
    waves, tidy, defects, left = [], [], [], []
    for heading, _, block in tables(text.splitlines()):
        header = [bare(cell).lower() for cell in plandoc.cells(block[0])]
        steps_table = header[:2] == ["step", "wave"]
        if "status" not in header or not (steps_table or heading == "Found"):
            continue
        column = header.index("status")
        for line in block[1:]:
            row = plandoc.cells(line)
            if plandoc.SEPARATOR.match(line) or len(row) <= column:
                continue
            if steps_table:
                if status_of(row[column]) not in archive.SETTLED:
                    return [], [], 0, []
                waves.append(ROUND.fullmatch(bare(row[1])))
                continue
            problem = row[header.index("problem")] if "problem" in header else ""
            if status_of(row[column]) == "open":
                (tidy if is_tidy(problem) else defects).append(bare(row[0]))
            elif status_of(row[column]) == "left" and not is_tidy(problem):
                left.append(bare(row[0]))
    if not waves:
        return [], [], 0, []
    return tidy, defects, 1 + max(int(match.group(1)) if match else 0 for match in waves), left


def by_package(text, items):
    """ITEMS, IDs of found items of TEXT, a plans/progress.md, grouped by the package of their rows, as
    "F-5 (money); F-6, F-17 (backend)"."""
    groups = {}
    for row in metrics.table_with(text, "Package", "Problem", "Status"):
        item = bare(row.get("ID", ""))
        if item in items:
            groups.setdefault(bare(row["Package"]), []).append(item)
    return "; ".join(f"{', '.join(ids)} ({package or 'no package'})" for package, ids in groups.items())


def sent_to_fix(events, text, items):
    """The ones of ITEMS, open found items of TEXT, a plans/progress.md, that a done extra step was sent to fix, each
    with that step: its Notes, or its text from the orchestrator in EVENTS, name the item, and another step found it."""
    said = {}
    for event in events:
        if event.get("step_text"):
            said[event.get("step")] = event["step_text"]
    found_in = {
        bare(row.get("ID", "")): row.get("Found in", "") for row in metrics.table_with(text, "Problem", "Status")
    }
    sent = {}
    for row in metrics.table_with(text, "Step", "Wave", "Status"):
        step = bare(row["Step"])
        if not EXTRA_STEP.fullmatch(step) or status_of(row["Status"]) != "done":
            continue
        named = re.findall(r"\bF-\d+\b", f"{row.get('Notes', '')} {said.get(step, '')}")
        for item in items:
            if item in named and step not in EXTRA_STEP.findall(found_in.get(item, "")):
                sent[item] = step
    return sent


def chained(events, text, items, fixed=()):
    """The ones of ITEMS, open found items of TEXT, a plans/progress.md, in whose file another defect is `fixed`, or in
    FIXED, each with those defects. The arbiter decides such an item (Finish, step 2); one it has decided in EVENTS is
    not named again."""
    decided = " ".join(event.get("report") or "" for event in events if "arbiter" in (event.get("agent_type") or ""))
    places, done = {}, []
    for row in metrics.table_with(text, "File", "Problem", "Status"):
        item = bare(row.get("ID", ""))
        places[item] = set(re.findall(r"[^\s`,()]*[/.][^\s`,()]+", row["File"]))
        if not is_tidy(row["Problem"]) and (item in fixed or status_of(row["Status"]) == "fixed"):
            done.append(item)
    chains = {}
    for item in items:
        after = [other for other in done if other != item and places[other] & places.get(item, set())]
        if after and not re.search(rf"\b{item}: (?:FIX|LEAVE)\b", decided):
            chains[item] = after
    return chains


def cleanup_reminder(plans, text):
    """The reminder about the cleanup items of TEXT, the progress file in PLANS, that are fixed but still `open`, or None."""
    still_open = open_items(text, "Cleanup")
    if not still_open:
        return None
    fixed = fixed_cleanup(archive.read_events(plans / "events.jsonl"))
    items = [item for item in still_open if item in fixed]
    return CLEANED.format(items=", ".join(items)) if items else None


def found_reminder(plans, text):
    """The reminder about the found items of TEXT, the progress file in PLANS, at the finish of its run, or None."""
    tidy, defects, number, left = found_at_finish(text)
    if not (tidy or defects or left):
        return None
    if config.load(plans.parent)["found_items"] != "fix":
        return ASK.format(items=", ".join(tidy + defects)) if tidy or defects else None
    if not (tidy or defects):
        return CLOSED.format(items=", ".join(left))
    context = REMINDER
    if tidy:
        context += TIDY.format(items=", ".join(tidy))
    chains = {}
    if defects and number > 1:
        events = archive.read_events(plans / "events.jsonl")
        sent = sent_to_fix(events, text, defects)
        if sent:
            context += FIXED.format(items=", ".join(f"{item} ({step})" for item, step in sent.items()))
        defects = [item for item in defects if item not in sent]
        if defects and number > MAX_ROUNDS:
            return context + NO_MORE_ROUNDS.format(items=", ".join(defects), rounds=MAX_ROUNDS)
        chains = chained(events, text, defects, sent)
        defects = [item for item in defects if item not in chains]
    if defects:
        # With several, an orchestrator may give each its own step, and each step runs the whole tests of the package.
        grouped = by_package(text, defects) if len(defects) > 1 else ""
        items, split = (grouped, ONE_PER_PACKAGE) if grouped else (", ".join(defects), "")
        context += DEFECTS.format(items=items, split=split, round=number, rounds=MAX_ROUNDS)
    if chains:
        items = "; ".join(f"{item}, with {' and '.join(after)} under `after:`" for item, after in chains.items())
        context += CHAINED.format(items=items, round=number, rounds=MAX_ROUNDS)
    return context


def reminders(plans, text):
    """What the state of TEXT, the progress file in PLANS, calls for next that an orchestrator tends to forget. Raises
    config.ConfigError when the project's configuration cannot be read."""
    return [line for line in (cleanup_reminder(plans, text), found_reminder(plans, text)) if line]


def place(cell):
    """The first path of CELL, a File cell, and how many more it names: one may list a dozen, with their symbols."""
    first, *others = re.findall(r"[^\s`,()]+", cell) or [""]
    more = len({word for word in others if "/" in word} - {first})
    return first + (f" and {more} more" if more else "")


def found_lines(text):
    """The Found table of TEXT, a plans/progress.md, for the user at the end of a run that closes the found items
    itself: a line for each item fixed, then for each one left, with the reason, and one line for all the tidying. No
    lines when the table has no items."""
    lines, tidy = {"fixed": [], "left": [], "open": []}, []
    for row in metrics.table_with(text, "File", "Problem", "Status"):
        status, problem = status_of(row.get("Status", "")), row.get("Problem", "")
        if status not in lines:
            continue
        item = f"{bare(row.get('ID', ''))}, {place(row['File'])}"
        if status == "left" and is_tidy(problem):
            tidy.append(item)
            continue
        label = LABEL.match(problem)
        problem = SENTENCE_END.split(problem[label.end() if label else 0 :].strip())[0]
        line = f"- {status}: {item}: {problem}"
        reason = re.sub(r"^\W*left\W*", "", row["Status"].strip(), flags=re.IGNORECASE)
        lines[status].append(f"{line} Left because: {reason}" if status == "left" and reason else line)
    if tidy:
        lines["left"].append(f"- left, only tidying: {'; '.join(tidy)}")
    printed = lines["fixed"] + lines["left"] + lines["open"]
    closed = "" if lines["open"] else ", all closed"
    return [f"Problems found outside the task{closed}:", *printed] if printed else []
