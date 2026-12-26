"""The retro reports in the archive: `hone retro`, `hone retro-page` and `hone save-retro`.

`hone retro --history` is the short memory of all of them: what each proposed, for which problem, and how the next one
judged it. The reports themselves are too long to read together.

/hone:retro writes a report and saves it with `hone save-retro`; its line "Runs covered: a, b" marks those runs as
reviewed (hone.archive.covered_runs).

Standard library only.
"""

import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from hone import archive, storage
from hone.page import retro_page

NOTES = "retro-notes.md"  # /hone:retro: the defects of each run, kept on disk as it reads them
HISTORY_CHARS = 220  # of a problem or a mark in the history: enough to tell which defect it is about


def retro_file(date=None):
    """The stored retro report of DATE, or the latest one; None when there is none."""
    retros = sorted((archive.archive_dir() / "retros").glob("*.md"))
    if date:
        retros = [r for r in retros if r.stem == date]
    return retros[-1] if retros else None


def shortened(text, limit=HISTORY_CHARS):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def marks(lines):
    """The marks a report gives the previous proposals: each top-level list item or table row, shortened. The details
    under an item are left out."""
    found, item = [], []
    for line in [*lines, ""]:
        starts = re.match(r"[-*] ", line)
        if item and (starts or not line.strip() or re.match(r"\s+[-*] ", line)):
            found.append(shortened(" ".join(item)))
            item = []
        if starts:
            item = [line]
        elif item:
            item.append(line)
        elif line.startswith("|") and not re.match(r"\|[\s:|-]+$", line):
            found.append(shortened(line))
    return found


def history(date, text):
    """One report in short: its proposals, each with its problem, and its marks for the previous ones."""
    out = [f"## {date}"]
    lines = text.splitlines()
    for section in ("Proposals", "Weakens a safeguard"):
        block = "\n".join(section_named(lines, section))
        for proposal in re.split(r"^### ", block, flags=re.MULTILINE)[1:]:
            title, _, body = proposal.partition("\n")
            problem = re.search(
                r"\*\*Problem:?\*\*:?\s*(.*?)(?=^\s*-\s+\*\*|\n\s*\n|\Z)", body, re.MULTILINE | re.DOTALL
            )
            out.append(f"- {title.strip()}" + (f" — {shortened(problem.group(1))}" if problem else ""))
    judged = marks(section_named(lines, "Previous proposals"))
    return out + (["", "Marks for earlier proposals:", *judged] if judged else [])


def section_named(lines, name):
    """The lines under "## NAME" up to the next heading of that level."""
    start = next((i for i, line in enumerate(lines) if line.strip() == f"## {name}"), None)
    if start is None:
        return []
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start + 1 : end]


def cmd_retro(args):
    if args.history:
        reports = sorted((archive.archive_dir() / "retros").glob("*.md"))
        parts = ["\n".join(history(report.stem, report.read_text(encoding="utf-8"))) for report in reports]
        print("\n\n".join(parts) or "No retro yet.")
        return
    retro = retro_file(args.date)
    if not retro:
        print(f"No retro for {args.date}." if args.date else "No retro yet.")
        return
    sys.stdout.write(retro.read_text(encoding="utf-8"))


def cmd_retro_page(args):
    retro = retro_file(args.date)
    if not retro:
        raise SystemExit(f"No retro for {args.date}." if args.date else "No retro yet.")
    # Outside the repository by default, so that the page never ends up in a commit of the project.
    default = Path(tempfile.gettempdir()) / f"hone-retro-{storage.repo_key()}-{retro.stem}.html"
    out = Path(args.out) if args.out else default
    out.parent.mkdir(parents=True, exist_ok=True)
    page = retro_page(retro.read_text(encoding="utf-8"), retro.stem, storage.repo_name())
    out.write_text(page, encoding="utf-8")
    print(out.resolve())


def cmd_save_retro(args):
    source = Path(args.file)
    if not source.is_file():
        raise SystemExit(f"No file {source}.")
    date = args.date or f"{datetime.now():%Y-%m-%d}"
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise SystemExit(f"DATE must be YYYY-MM-DD, not {date}.")
    text = source.read_text(encoding="utf-8")
    if not re.search(r"^Runs covered:\s*\S", text, re.MULTILINE):
        raise SystemExit("The report has no 'Runs covered: <run_id>, ...' line; the runs would stay pending.")
    if not re.search(r"^Audit covered:\s*\S", text, re.MULTILINE):
        raise SystemExit(
            "The report has no 'Audit covered: <audit file>, RF-<n>' line (or 'none');"
            " the next retro would review the same audit again."
        )
    retros = archive.archive_dir() / "retros"
    retros.mkdir(parents=True, exist_ok=True)
    (retros / f"{date}.md").write_text(text, encoding="utf-8")
    source.unlink()
    (archive.worktree_root() / "plans" / NOTES).unlink(missing_ok=True)  # the report holds what they were for
    archive.publish_archive(f"Saved retro {date}", f"retro: {date}")
    print(f"Saved retro {date}; {source} removed.")
