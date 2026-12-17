"""The Markdown of the run's files (plans/implementation-plan.md, plans/requirements.md): sections, steps, their
fields, and the items the documents define under IDs. `hone brief` and `hone check-plan` read the plan through it.

Standard library only.
"""

import re

ID = r"[A-Z][A-Z0-9]*-\d+[a-z]?(?:\.\d+)?"  # REQ-1, AC-12, AC-4b, P-001, D-3, AM-1.2
ANY_ID = re.compile(rf"\b{ID}\b")
ID_RANGE = re.compile(r"\b([A-Z][A-Z0-9]*)-(\d+)\s*(?:to|–|—|\.\.)\s*\1-(\d+)\b")  # "AC-1 to AC-7"
TABLE_ID = re.compile(rf"^[*`]*({ID})(?![\w.-])")
LIST_ID = re.compile(rf"^(\s*)[-*]\s+[*`]*({ID})[*`]*\s*[:.—–-]")
SEPARATOR = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
HEADING_ID = re.compile(rf"^(#+)\s+[*`]*({ID})[*`]*\s*[:.—–-]")


def cells(line):
    """The cells of a Markdown table row. A pipe stays in its cell when it is escaped or inside a code span
    (`a || b`), as agents write code in a cell; the outer pipes are optional."""
    text = line.strip()
    if text in ("", "|"):
        return []
    found, start, i, fence = [], 0, 0, 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == "`":
            run = len(text[i:]) - len(text[i:].lstrip("`"))
            if not fence and text.find("`" * run, i + run) != -1:
                fence = run  # a span opens only where a closing run follows
            elif run == fence:
                fence = 0
            i += run
            continue
        if text[i] == "|" and not fence:
            found.append(text[start:i].strip())
            start = i + 1
        i += 1
    found.append(text[start:].strip())
    if text.startswith("|"):
        found = found[1:]
    if len(found) > 1 and found[-1] == "" and text.endswith("|"):
        found = found[:-1]
    return found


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


def read_lines(path):
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
