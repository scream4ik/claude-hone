"""`hone progress`: writes plans/progress.md, the state of a /hone:development run.

The orchestrator says what happened; this module puts it into the tables. A model that edits a Markdown table by hand
leaves the old cells behind a new note, forgets a Status or adds a cell of its own, and `hone brief` then reads the
row wrong. The statuses that a launch decides are not the orchestrator's either: hooks/mark_launch.py sets `coding`,
`review`, `arbitration` and the status of a gate (lib/hone/gates.py) here when it launches the sub-agent, and counts the
fix round when a coder gets the changes that a review asked for: an orchestrator that counts them itself may leave out
all of a run, and the limit then never holds.

What the command takes, as arguments or as lines on stdin (USAGE below), becomes cells here: a pipe is escaped, a
number is given, an amendment is copied from the arbiter's report. One call is all or nothing: with an error in it the
file stays as it was. Standard library only.
"""

import os
import re
import select
import stat
import sys
import time
from pathlib import Path

from hone import archive, brief, config, gates, metrics, plandoc, progress, stops

USAGE = """\
hone progress S1=done -  <<'EOF'      `-`: more entries on stdin, one a line; a text may run over several lines

  S1=done  S2,S3=pending  S4=fix      the status of a step. The launch of a sub-agent sets coding, review and
                                      arbitration, and counts the fix round after a review that requested changes:
                                      do not record them. `fix` counts one for a failed command or an undo (2.2)
  CL-1,CL-2=fixed  "F-3=left: tidy"   the status of a cleanup or found item: open, fixed or left: <reason>

  NOTE: S1 | <text>                                 add to the step's Notes, or to an item's text (F-3)
  CLEANUP: <step> | <package> | <file> | <change>   a cleanup item, open; the command numbers it
  FOUND: <step> | <package> | <file> | <problem>    a found item, open
  AGAIN: F-2 | <step>                               a found item the table holds, found again in another step
  AMEND: <step>                                     the amendments of the arbiter's last reply on the step
  STEP: <new ID> | <wave> | <notes>                 a row for a step the plan does not have, pending
  STOP: <step> | <reason> | touches: <what>         the step is blocked and waits for the user; `touches`: the IDs,
                                                    contract items (2.3), done steps and files the answer may change,
                                                    or `only this step`. Without it every other step waits too
  ANSWER: <step> | <the user's answer>              the Resolution of that stop
  SKIP: <step> | <gate> | <the user's words>        the user lets the step go on without this gate of the project

An amendment of the user's own goes on stdin as the arbiter writes one: AMENDMENT: <old> → <new>, STEPS:, INTENT:,
STILL CATCHES:, CODE CHANGE:.
"""

STEP_HEADER = ("Step", "Wave", "Status", "Fix rounds", "Arbitrations", "Amendments", "Notes")
TABLES = {
    "Amendments": ("ID", "Steps", "Replaces", "With", "Intent", "Still catches", "Code change"),
    "Cleanup": ("ID", "Package", "Found in", "File", "Change", "Status"),
    "Found": ("ID", "Package", "Found in", "File", "Problem", "Status"),
    "Stops": ("Step", "Reason", "Resolution"),
}
SET = re.compile(r"((?:[A-Za-z][\w.-]*)(?:\s*,\s*[A-Za-z][\w.-]*)*)\s*=\s*(.+)", re.DOTALL)
ITEM = re.compile(r"(CL|F)-\d+")
# Between the entries of `CL-1=fixed,CL-2=fixed`, which is one word to the shell.
NEXT_SET = re.compile(r"\s*[,;]\s*(?=[A-Z][A-Z-]*\d+[a-z]?(?:\s*,\s*[A-Z][A-Z-]*\d+[a-z]?)*=[a-z])")
ADDED_STEP = re.compile(r"N\d+")  # a step the arbiter planned during the run (docs/adding-steps.md)
# The entries of stdin, each with the number of its parts; the last part takes the rest, pipes included.
ENTRIES = {"NOTE": 2, "CLEANUP": 4, "FOUND": 4, "AGAIN": 2, "AMEND": 1, "STEP": 3, "STOP": 2, "ANSWER": 2,
           "SKIP": 3}  # fmt: skip
ENTRY = re.compile(rf"({'|'.join(ENTRIES)}):\s*(.*)", re.DOTALL)
STATUS_WORDS = "|".join(dict.fromkeys([*progress.STEP_STATUS, "fix", "open", "fixed"]))
# A line of stdin that starts an entry. A line of code in an amendment, `LIMIT = 3`, starts none, but `S1=finished`
# does: joined to the text before it, a wrong status would pass unseen.
STARTS = re.compile(
    rf"(?:{'|'.join(ENTRIES)}):|[A-Z][\w.-]*(?:\s*,\s*[A-Z][\w.-]*)*\s*=\s*(?:{STATUS_WORDS})\b"
    r"|[A-Z][A-Z-]*\d+[a-z]?(?:,[A-Z][A-Z-]*\d+[a-z]?)*=[a-z]"
)
# A field of an arbiter's amendment at the start of its line, in the markup and with the notes arbiters add to it.
FIELD = re.compile(
    r"^[ \t]*(?:[-*#>]+[ \t]+)?\**([A-Z][A-Z _]{2,}?)\**(?:[ \t]*\([^)\n]*\)|[ \t]+(?:AM-)?\d[\d.]*)?\**:\**",
    re.MULTILINE,
)
AMENDMENT_FIELDS = ("AMENDMENT", "STEPS", "INTENT", "STILL CATCHES", "CODE CHANGE")
RULE = re.compile(r"^[ \t]*(?:-{3,}|#{1,6}[ \t].*)$", re.MULTILINE)
ARROW = re.compile(r"\s*(?:→|->)\s*")
FIX_ROUNDS = 3  # how many a step gets before the orchestrator asks the user (skills/development/SKILL.md, 2.4)
LOCK_SECONDS = 5  # how long a writer waits for another; a lock older than twice that was left by one that died


class Refused(Exception):
    """What the command was given that it cannot record; nothing is written."""


# ---------------------------------------------------------------- cells and rows


def cell(text):
    """TEXT as one cell of a table: on one line, a pipe outside code escaped, and a backtick with no partner escaped,
    which would otherwise open a code span that runs into the next cell."""
    text = re.sub(r"\s+", " ", text).strip()
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            out.append(text[i : i + 2])
            i += 2
            continue
        if text[i] == "`":
            run = re.match(r"`+", text[i:]).group()
            end = text.find(run, i + len(run))
            if end == -1:
                out.append("\\`" * len(run))
                i += len(run)
            else:
                out.append(text[i : end + len(run)])
                i = end + len(run)
            continue
        out.append("\\|" if text[i] == "|" else text[i])
        i += 1
    joined = "".join(out)
    # A backslash at the very end would escape the pipe that closes the cell.
    return joined + " \\" if re.search(r"(?<!\\)(?:\\\\)*\\$", joined) else joined


def row(cells):
    return "| " + " | ".join(cells) + " |"


class Table:
    """One table of LINES: its header and its rows, each with its place in LINES."""

    def __init__(self, lines, title):
        self.lines, self.title = lines, title
        for heading, start, block in progress.tables(lines):
            header = [progress.bare(name) for name in plandoc.cells(block[0])]
            named = [name.lower() for name in header]
            if (named[:1] == ["step"] and "status" in named) if title == "Steps" else heading == title:
                self.header, self.start, self.end = named, start - 1, start - 1 + len(block)
                return
        raise Refused(f"plans/progress.md has no {title} table: restore its heading, header and separator line.")

    def rows(self):
        """(place in the lines, cells) of every row."""
        for at in range(self.start + 1, self.end):
            cells = plandoc.cells(self.lines[at])
            if any(cells) and not plandoc.SEPARATOR.match(self.lines[at]):
                yield at, cells

    def find(self, key):
        found = [(at, cells) for at, cells in self.rows() if progress.bare(cells[0]) == key]
        return found[-1] if found else None

    def keys(self):
        return [progress.bare(cells[0]) for _, cells in self.rows()]

    def next_id(self, prefix):
        numbers = [int(m.group(1)) for key in self.keys() for m in [re.match(rf"{prefix}-(\d+)", key)] if m]
        return f"{prefix}-{max(numbers, default=0) + 1}"

    def add(self, cells):
        self.lines.insert(self.end, row(cells))
        self.end += 1

    def get(self, cells, column):
        at = self.header.index(column) if column in self.header else len(cells)
        return cells[at] if at < len(cells) else ""

    def put(self, at, cells, column, value):
        """Write VALUE, a cell, into COLUMN of the row CELLS at line AT; a table without the column keeps none. A row
        that an edit by hand left too long keeps its surplus cells in the last one."""
        if column not in self.header:
            return cells
        width = len(self.header)
        if len(cells) > width:
            cells = cells[: width - 1] + ["; ".join(filter(None, cells[width - 1 :]))]
        cells = cells + [""] * (width - len(cells))
        cells[self.header.index(column)] = value
        self.lines[at] = row(cells)
        return cells


# ---------------------------------------------------------------- the file


def new_text(plans):
    """The progress file of a run that starts: every step of the plan in PLANS, pending, and the empty tables."""
    plan = plandoc.read_lines(plans / "implementation-plan.md")
    if not plan:
        raise Refused("No plans/implementation-plan.md here: there is no run to record.")
    steps = progress.planned_steps(plans)
    if not steps:
        raise Refused(
            "plans/implementation-plan.md names no steps: neither an execution graph nor `### <ID>:` headings."
        )
    title = re.sub(r"^#\s*(?:Implementation plan\s*[:.—–-]\s*)?", "", plan[0], flags=re.IGNORECASE).strip()
    out = [f"# Progress: {title}", ""]
    out += [row(STEP_HEADER), "|" + "---|" * len(STEP_HEADER)]
    out += [row([step, cell(wave), "pending", "0", "0", "", ""]) for step, wave in steps.items()]
    for name, header in TABLES.items():
        out += ["", f"## {name}", "", row(header), "|" + "---|" * len(header)]
    return "\n".join(out) + "\n"


class Lock:
    """One writer of the progress file at a time: the orchestrator records a report and launches the next sub-agent in
    one message, so the command and the hook run together."""

    def __init__(self, plans):
        self.path = plans / ".progress.lock"

    def __enter__(self):
        end = time.monotonic() + LOCK_SECONDS
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except (FileExistsError, PermissionError) as error:  # Windows denies it while the other one deletes it
                if time.monotonic() > end:
                    if not self.path.exists():
                        raise  # the folder itself cannot be written
                    raise Refused("Another hone command is writing plans/progress.md: run this one again.") from error
            try:
                if time.time() - self.path.stat().st_mtime > 2 * LOCK_SECONDS:
                    self.path.unlink()
                    continue
            except OSError:
                pass
            time.sleep(0.02)

    def __exit__(self, *_):
        try:
            self.path.unlink()
        except OSError:
            pass


def update(plans, change):
    """Run CHANGE on the lines of the progress file in PLANS, which a new run gets here, and write them; returns what
    CHANGE returned and the new text. Nothing is written when CHANGE raises."""
    path = plans / "progress.md"
    with Lock(plans):
        text = path.read_text(encoding="utf-8") if path.exists() else new_text(plans)
        lines = text.splitlines()
        result = change(lines)
        text = "\n".join(lines) + "\n"
        temporary = plans / ".progress.tmp"
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    return result, text


# ---------------------------------------------------------------- what can be recorded


def one_step(lines, step):
    table = Table(lines, "Steps")
    found = table.find(step)
    if not found:
        raise Refused(
            f"{step}: no such step in plans/progress.md. A step the plan does not have needs a STEP line first."
        )
    return (table, *found)


def set_step(lines, step, status, gate_statuses=()):
    """Set the STATUS of STEP: one of the format's or of GATE_STATUSES, or `fix`, a fix round that counts. Sending a
    step to the arbiter counts as one arbitration."""
    counted, status = status == "fix", "coding" if status == "fix" else status
    known = (*progress.STEP_STATUS, *gate_statuses)
    if status not in known:
        raise Refused(f"{step}={status}: a step is {', '.join(known)}, or `fix`. Reasons go in a NOTE line.")
    table, at, cells = one_step(lines, step)
    before = progress.status_of(table.get(cells, "status"))
    column = "fix rounds" if counted else "arbitrations" if status == "arbitration" != before else None
    said = f"{step} {status}"
    if column:
        number = metrics.to_int(table.get(cells, column)) + 1
        cells = table.put(at, cells, column, str(number))
        said += f" ({column[:-1]} {number})"
    if status == "done" and before == "coding":
        # Not refused: a round after the approval, one for a line of text, may end without another review.
        said += " (its last round has no review yet: a step is done once a review approves it, so launch the review)"
    table.put(at, cells, "status", status)
    return said


def changes_requested(plans, step):
    """Whether the newest report on STEP is a review, or a gate, that requested changes: the next round of its coder
    counts, and one that the step is `coding` for has been counted."""
    events = [e for e in metrics.agent_reports(archive.read_events(plans / "events.jsonl")) if e.get("step") == step]
    if not events or not (events[-1].get("kind") == "review" or metrics.is_gate(events[-1])):
        return False
    return (events[-1].get("head") or {}).get("VERDICT") == "CHANGES_REQUESTED"


def count_once(lines, step, status, plans, gate_statuses):
    """set_step for an entry of the orchestrator. `fix` for a round that the launch of its coder has counted, or that an
    earlier `fix` has, counts nothing more."""
    if status == "fix":
        table, _, cells = one_step(lines, step)
        if progress.status_of(table.get(cells, "status")) == "coding" and changes_requested(plans, step):
            return f"{step} coding (fix round {metrics.to_int(table.get(cells, 'fix rounds'))}, counted already)"
    return set_step(lines, step, status, gate_statuses)


def one_item(lines, item):
    """The table of ITEM, its place and its cells, which match the header: a row with more or fewer has lost its place."""
    table = Table(lines, "Cleanup" if item.startswith("CL") else "Found")
    found = table.find(item)
    if not found:
        raise Refused(f"{item}: no such item in the {table.title} table.")
    at, cells = found
    if len(cells) != len(table.header):
        raise Refused(f"{item}: its row has {len(cells)} cells, its header {len(table.header)}: correct the row first.")
    return table, at, cells


def set_item(lines, item, status):
    word = progress.status_of(status)
    wrong = not re.match(r"left\s*:\s*\S", status) if word == "left" else "=" in status
    if word not in ("open", "fixed", "left") or wrong:
        raise Refused(f"{item}={status}: an item is `open`, `fixed` or `left: <reason>`.")
    table, at, cells = one_item(lines, item)
    table.put(at, cells, "status", cell(status))
    return f"{item} {word}"


def note(lines, step, text):
    if ITEM.fullmatch(step):
        # What the arbiter decided of an item belongs to it, not to a step: it goes after what the item says.
        table, at, cells = one_item(lines, step)
        column = "change" if step.startswith("CL") else "problem"
        # A sentence of its own: `hone finish` prints the first one of an item.
        said = re.sub(r"(?<=[^.?!])$", ".", table.get(cells, column))
        table.put(at, cells, column, f"{said} Note: {cell(text)}".strip())
        return f"{step} noted"
    table, at, cells = one_step(lines, step)
    table.put(at, cells, "notes", "; ".join(filter(None, [table.get(cells, "notes").rstrip("; "), cell(text)])))
    return f"{step} noted"


def skip_gate(lines, step, gate, words, packages):
    """Record that the user gave up GATE for STEP, in the step's Notes, where hone looks for it before `done`."""
    known = gate_names(packages)
    if gate not in known:
        raise Refused(f"SKIP: no gate {gate!r} in `hone config`{': ' + ', '.join(known) if known else ''}.")
    note(lines, step, gates.SKIPPED.format(gate=gate) + words)
    return f"{step} goes on without the gate {gate}"


def gate_names(packages):
    return list(dict.fromkeys(gate["status"] for package in packages or [] for gate in package.get("gates", ())))


def finish_step(lines, step, plans, packages):
    """Refuse `done` for STEP while a gate of its package has not passed it. Returns what to add when hone cannot tell."""
    table, _, cells = one_step(lines, step)
    why = gates.unfinished(plans, step, packages, table.get(cells, "notes"))
    if why:
        raise Refused(f"{step}=done: {why}")
    if gates.has_gates(packages) and not gates.Step(plans, step, packages).package:
        return " (hone cannot tell its package, so it asked for no gate)"
    return ""


def add_item(lines, title, packages, parts):
    step, package, file, text = parts
    one_step(lines, step)
    package = progress.bare(package)
    known = [p["name"] for p in packages or []]
    if len(known) > 1 and package not in known and not (title == "Found" and package == "none"):
        raise Refused(f"{title.upper()}: no package {package!r} in `hone config`: {', '.join(known)}.")
    table = Table(lines, title)
    item = table.next_id("CL" if title == "Cleanup" else "F")
    table.add([item, cell(package), step, cell(file), cell(text), "open"])
    return f"{item} open"


def again(lines, item, step):
    table = Table(lines, "Found")
    found = table.find(item)
    if not found:
        raise Refused(f"AGAIN: {item} is not in the Found table.")
    one_step(lines, step)
    at, cells = found
    if not re.search(rf"\b{re.escape(step)}\b", table.get(cells, "found in")):
        table.put(at, cells, "found in", f"{table.get(cells, 'found in')}, {step}")
    return f"{item} found in {step} too"


def add_step(lines, step, wave, notes):
    table = Table(lines, "Steps")
    found = table.find(step)
    if found and table.get(found[1], "wave"):
        raise Refused(f"STEP: {step} is in the Steps table already.")
    if not progress.STEP_NAME.fullmatch(step):
        raise Refused(f"STEP: {step!r} is no step ID such as N1 or X1.")
    if progress.EXTRA_STEP.fullmatch(step) and wave != "user" and not progress.ROUND.fullmatch(wave):
        raise Refused(f"STEP: the wave of the extra step {step} is `R<n>`, its round of found items, or `user`.")
    if not found:
        found = new_row(table, step, "pending")
    cells = table.put(*found, "wave", cell(wave))
    table.put(found[0], cells, "notes", cell(notes))
    return f"{step} {progress.status_of(table.get(cells, 'status'))}"


def new_row(table, step, status):
    values = {"step": step, "status": status, "fix rounds": "0", "arbitrations": "0"}
    table.add([values.get(name, "") for name in table.header])
    return table.find(step)


def accepted(lines, step, notes):
    """Refuse STEP, one the arbiter added during the run, until the Stops table holds the user's answer about its RP-<n>:
    an orchestrator that had just passed on the user's choice ran such a step without asking."""
    plan = re.search(r"\bRP-\d+\b", notes)
    if not plan:
        raise Refused(f"STEP: the notes of {step} name the RP-<n> in plans/added-steps.md that plans it.")
    table = Table(lines, "Stops")
    for _, cells in table.rows():
        if re.search(rf"\b{plan.group()}\b", table.get(cells, "reason")) and table.get(cells, "resolution"):
            return
    raise Refused(
        f"STEP: {step} runs only once the user has accepted {plan.group()}, and the Stops table has no answer of theirs"
        f" about it. Record `STOP: <the reporting step> | {plan.group()} waits for the user's OK`, show the user the new"
        ' steps and ask "Run these steps?". After their yes, record this again with `ANSWER: <that step> | <the answer>`.'
    )


def stop(lines, step, reason, plans, packages):
    reason, touches = stops.split_reason(reason, step)
    held = stops.holds_all(plans, step)
    if held:
        touches = None
    plan = stops.Plan(plans, packages)
    unknown = [item for item in touches or [] if not plan.knows(item)]
    if unknown:
        raise Refused(
            f"STOP: {', '.join(unknown)} is in neither the plan nor the requirements. After `touches:` go IDs, contract"
            " items by number (2.3), done steps and files, with commas between them, or `only this step`. Leave"
            " `touches` out when it is not clear what the answer may change: every step then waits."
        )
    set_step(lines, step, "blocked")
    Table(lines, "Stops").add([step, cell(stops.kept(reason, touches)), ""])
    return f"{step} blocked, waits for the user" + (f" ({held}, so every other step waits too)" if held else "")


def answer(lines, step, text):
    table = Table(lines, "Stops")
    waiting = [
        (at, cells)
        for at, cells in table.rows()
        if progress.bare(cells[0]) == step and progress.status_of(table.get(cells, "resolution")) in progress.UNANSWERED
    ]
    if not waiting:
        raise Refused(f"ANSWER: {step} has no stop that waits for an answer.")
    table.put(*waiting[-1], "resolution", cell(text))
    return f"{step}: answer recorded"


# ---------------------------------------------------------------- amendments


def amendment_blocks(text):
    """The AMENDMENT blocks of TEXT, an arbiter's reply, each as its fields by name."""
    marks = list(FIELD.finditer(text))
    blocks = []
    for mark, following in zip(marks, [*marks[1:], None]):
        name = mark.group(1)
        value = text[mark.end() : following.start() if following else len(text)]
        value = RULE.split(value)[0].strip()
        if name == "AMENDMENT":
            blocks.append({name: value})
        elif blocks and name in AMENDMENT_FIELDS:
            blocks[-1].setdefault(name, value)
    return blocks


def old_and_new(text):
    """The Replaces and With of "<old> → <new>": the arrow after the closing quote, for a quote may hold one too."""
    arrow = re.search(r"(?<=[\"”`)])\s*(?:→|->)\s*(?=\S)", text) or ARROW.search(text)
    return (text[: arrow.start()], text[arrow.end() :]) if arrow else (text, "as Replaces says")


def steps_named(text, known):
    """The steps of a STEPS field. Arbiters add why no other step is meant, and name those: the list at the start
    counts, and only without one the steps named anywhere in the field."""
    text = text.replace("`", "").replace("*", "")
    first_part = re.split(r"[.;:]\s|\s[—–-]\s|\n", re.sub(r"\([^()]*\)", " ", text).strip())[0]
    name = r"(?<![\w.-])([A-Z][\w-]*)"
    for part in (first_part, text):
        named = []
        for first, last in re.findall(rf"{name}(?:\s*(?:\bto\b|–|—|\.\.)\s*([A-Z][\w-]*))?", part):
            if last and first in known and last in known:
                named += known[known.index(first) : known.index(last) + 1]
            else:
                named += [step for step in (first, last) if step in known]
        if named:
            return list(dict.fromkeys(named))
    return []


def shared(blocks, at, name):
    """The field NAME of the block AT: one field may stand for several blocks, so a block without it takes that of the
    next block, else of the one before."""
    order = [*blocks[at:], *reversed(blocks[:at])]
    return next((block[name] for block in order if block.get(name)), "")


def amend(lines, text, step=None):
    """Record the AMENDMENT blocks of TEXT as one amendment, a row per block, and name it in the rows of its steps.
    STEP: the one the arbiter's reply is about, whose block may name only a section of the plan."""
    blocks = amendment_blocks(text)
    if not blocks:
        raise Refused("AMEND: the text has no AMENDMENT block.")
    table, known = Table(lines, "Amendments"), Table(lines, "Steps").keys()
    ident, all_steps = table.next_id("AM"), []
    for at, block in enumerate(blocks):
        steps = steps_named(block.get("STEPS", ""), known) or ([step] if step else [])
        rest = [shared(blocks, at, name) for name in ("INTENT", "STILL CATCHES", "CODE CHANGE")]
        if not steps or not block["AMENDMENT"] or not all(rest):
            raise Refused(
                f"AMENDMENT block {at + 1} needs a step of the run in STEPS, and INTENT, STILL CATCHES and CODE CHANGE"
                " (`none` when there is none). Give the blocks on stdin, corrected."
            )
        old, new = old_and_new(block["AMENDMENT"])
        table.add([f"{ident}.{at + 1}", ", ".join(steps), *map(cell, (old, new, *rest))])
        all_steps += steps
    all_steps = list(dict.fromkeys(all_steps))
    for name in all_steps:
        steps_table, place, cells = one_step(lines, name)
        listed = [one for one in re.split(r"[,\s]+", steps_table.get(cells, "amendments")) if re.search(r"\w", one)]
        steps_table.put(place, cells, "amendments", ", ".join([*listed, ident]))
    return f"{ident} ({len(blocks)} row{'s' if len(blocks) > 1 else ''}): {', '.join(all_steps)}"


def arbiter_reply(plans, step):
    """The arbiter's last reply on STEP, from the run's log."""
    events = metrics.agent_reports(archive.read_events(plans / "events.jsonl"))
    replies = [e for e in events if e.get("kind") == "arbitration" and e.get("step") == step]
    if not replies:
        raise Refused(f"AMEND: plans/events.jsonl holds no reply of the arbiter on {step}: give its blocks on stdin.")
    if replies[-1].get("report_truncated"):
        raise Refused(
            f"AMEND: the arbiter's reply on {step} was too long for the log: give its AMENDMENT blocks on stdin."
        )
    return replies[-1].get("report") or ""


# ---------------------------------------------------------------- the command


def split_entries(text):
    """The entries of TEXT, the command's stdin: each starts on a line of its own and runs up to the next one. An
    amendment's blocks, from the first AMENDMENT on, are one entry; of a whole reply of the arbiter, only they count."""
    entries, amendment = [], False
    pasted_reply = text.lstrip().startswith("DECISION:")
    for line in text.splitlines():
        field = FIELD.match(line)
        if STARTS.match(line):
            entries.append(line)
            amendment = False
        elif field and field.group(1) == "AMENDMENT" and not amendment:
            entries.append(line)
            amendment = True
        elif entries:
            entries[-1] += "\n" + line
        elif line.strip() and not pasted_reply:
            raise Refused(f"Not an entry: {line.strip()[:80]!r}.\n\n{USAGE}")
    return entries


def statuses(entry):
    """Each step or item of ENTRY with its status: of `S1,S2=review`, and of `CL-1=fixed,CL-2=fixed` too."""
    found, rest = [], [entry]
    while rest:
        match = SET.fullmatch(rest.pop())
        if not match:
            raise Refused(f"Not an entry: {entry[:80]!r}.\n\n{USAGE}")
        value, *rest = NEXT_SET.split(match.group(2), maxsplit=1)
        found += [(key, value.strip()) for key in re.split(r"\s*,\s*", match.group(1))]
    return found


def apply(lines, entries, plans, packages):
    """Record ENTRIES in LINES; returns what to say of each."""
    said, new_steps = [], []
    # A new step's row first: the other entries may name the step. A gate the user gave up before the step is `done`.
    for entry in sorted(entries, key=lambda e: 0 if e.startswith("STEP:") else 1 if e.startswith("SKIP:") else 2):
        named = ENTRY.fullmatch(entry)
        if named:
            name, rest = named.groups()
            parts = [part.strip() for part in rest.split("|", ENTRIES[name] - 1)]
            if name == "STEP":
                parts += [""] * (3 - len(parts))
            if len(parts) < ENTRIES[name] or not all(parts[:2]) or (name != "STEP" and not parts[-1]):
                raise Refused(f"{entry[:80]!r}: {name} takes {ENTRIES[name]} parts.\n\n{USAGE}")
            parts[0] = progress.bare(parts[0])
            if name == "NOTE":
                said.append(note(lines, *parts))
            elif name in ("CLEANUP", "FOUND"):
                said.append(add_item(lines, name.capitalize(), packages, parts))
            elif name == "AGAIN":
                said.append(again(lines, *parts))
            elif name == "AMEND":
                said.append(amend(lines, arbiter_reply(plans, parts[0]), parts[0]))
            elif name == "STEP":
                said.append(add_step(lines, *parts))
                if ADDED_STEP.fullmatch(parts[0]):
                    new_steps.append((parts[0], parts[2]))
            elif name == "SKIP":
                said.append(skip_gate(lines, *parts, packages))
            elif name == "STOP":
                said.append(stop(lines, *parts, plans, packages))
            else:
                said.append(answer(lines, *parts))
            continue
        if FIELD.match(entry) and not SET.fullmatch(entry.splitlines()[0]):
            said.append(amend(lines, entry))
            continue
        for key, value in statuses(entry.strip()):
            if ITEM.fullmatch(key):
                said.append(set_item(lines, key, value))
                continue
            added = finish_step(lines, key, plans, packages) if value == "done" else ""
            said.append(count_once(lines, key, value, plans, gate_names(packages)) + added)
    for step, notes in new_steps:  # last: the user's answer may be among the entries
        accepted(lines, step, notes)
    return said


def stdin_text(asked):
    """The command's stdin when ASKED for with `-`. Without it, only what is there already: a heredoc whose `-` was
    forgotten. The Bash tool leaves stdin open and empty, so reading it anyway would wait for ever."""
    if not asked:
        try:
            if stat.S_ISCHR(os.fstat(0).st_mode) or not select.select([0], [], [], 0)[0]:
                return ""
        except (OSError, ValueError):  # Windows: select takes sockets only
            return ""
    return sys.stdin.read()


def state(plans):
    """The run in one line, for the command without an entry: each step's status, and the items still open."""
    try:
        lines = (plans / "progress.md").read_text(encoding="utf-8").splitlines()
    except OSError:
        return "No step has started: the first entry or launch creates plans/progress.md."
    steps, said = Table(lines, "Steps"), []
    for _, cells in steps.rows():
        said.append(f"{steps.get(cells, 'step')} {steps.get(cells, 'status')}")
    for title in ("Cleanup", "Found"):
        table = Table(lines, title)
        for _, cells in table.rows():
            if progress.status_of(table.get(cells, "status")) == "open":
                said.append(f"{table.get(cells, 'id')} open")
    return "; ".join(said)


def joined(words):
    """The entries among WORDS, the command's arguments, without `-`. An entry written without its quotes comes in
    pieces, `AMEND:` `S1` or `F-3=left:` `a` `copy`: one that ends with its colon takes the words up to the next entry."""
    entries, is_open = [], False
    for word in words:
        if word == "-":
            is_open = False
        elif is_open and not STARTS.match(word):
            entries[-1] += f" {word}"
        else:
            entries.append(word)
            is_open = word.endswith(":")
    return entries


def cmd_progress(args):
    root = Path(archive.worktree_root())
    plans = root / "plans"
    text = stdin_text("-" in args.entries)
    try:
        if not (plans / "implementation-plan.md").is_file():
            raise Refused(f"No plans/implementation-plan.md in {root}: there is no run to record.")
        entries = [*joined(args.entries), *split_entries(text)]
        packages = brief.load_packages(root)
        if not entries:
            lines = plandoc.read_lines(plans / "progress.md")
            waits = [*gates.reminders(plans, lines, packages), *stops.Run(plans, lines, packages).report()]
            print("\n".join([state(plans), *waits, "", USAGE]))
            return
        said, written = update(plans, lambda lines: apply(lines, entries, plans, packages))
    except Refused as error:
        raise SystemExit(f"Nothing recorded. {error}")
    print("; ".join(said))
    for line in gates.reminders(plans, written.splitlines(), packages):
        print(line)
    for line in stops.Run(plans, written.splitlines(), packages).report():
        print(line)
    for line in progress.problems(written, progress.planned_steps(plans), gate_names(packages)):
        print(f"- plans/progress.md, {line}")
    try:
        for reminder in progress.reminders(plans, written):
            print(reminder)
    except config.ConfigError:  # recorded all the same; `hone config` and `hone doctor` say what is wrong with it
        pass


def launched(plans, kind, step, known_only=False):
    """Set the status that the launch of a sub-agent gives STEP: KIND is implement, fix, review, arbitration or
    the status of a gate. A step the plan does not have may be launched in the message that records it, so its row may
    be missing yet: it gets one, and its STEP entry fills in the wave; not with KNOWN_ONLY, for a STEP that is a
    guess. Returns the number of the fix round that the launch starts, 0 when it starts none that counts."""
    status = "coding" if kind in metrics.CODER_KINDS else kind
    known = config.gate_statuses(plans.parent)

    def change(lines):
        table = Table(lines, "Steps")
        found = table.find(step)
        if not found:
            if known_only:
                raise Refused(f"{step}: no such step.")
            new_row(table, step, "pending")
        # A step the user left may still get a round that undoes its edits, in the message that marks it.
        elif progress.status_of(table.get(found[1], "status")) in ("left", status):
            return 0
        counts = status == "coding" and changes_requested(plans, step)
        set_step(lines, step, "fix" if counts else status, known)
        table, _, cells = one_step(lines, step)
        return metrics.to_int(table.get(cells, "fix rounds")) if counts else 0

    if not progress.STEP_NAME.fullmatch(step):
        return 0
    try:
        return update(plans, change)[0]
    except Refused:  # a plan without steps, or a table the format does not have
        return 0
