"""A retro report as a web page: the markdown that /hone:retro writes, converted into templates/retro.html.

The converter covers the markdown the reports use: headings, paragraphs, tables, nested lists whose items wrap onto
indented lines, block quotes, fenced code, inline code, bold and links. Everything else stays text. It escapes all
text, and the page loads no scripts, fonts or styles from elsewhere.

The template is a page body without the document around it (<!doctype>, <html>, <head>), as a Claude artifact is
published: the publisher adds that wrapper. A browser opens the file as it is too. Standard library only.
"""

import html
import re
from pathlib import Path
from string import Template

from hone import plandoc

TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "retro.html"

HEADING = re.compile(r"(#{1,4})\s+(.*\S)")
MARKER = re.compile(r"( *)([-*]|\d+[.)])\s+(.*)")
TABLE_RULE = re.compile(r"\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
LABEL = re.compile(r"\s*(\*\*)?[A-Z][\w /-]{0,40}:(\*\*)?\s")  # "Runs covered: …", "**Words:** …"
BOLD = re.compile(r"\*\*(.+?)\*\*")
LINK = re.compile(r"\[([^\]]+)\]\(((?:https?://|#)[^)\s]+)\)")


def inline(text):
    """Escape TEXT and mark up its code spans, bold and links; code spans keep their text as it is."""
    out = []
    for i, part in enumerate(re.split(r"(`[^`]+`)", text)):
        if i % 2:
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        part = BOLD.sub(r"<strong>\1</strong>", html.escape(part, quote=False))
        out.append(LINK.sub(lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', part))
    return "".join(out)


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def starts_block(lines, i):
    line = lines[i]
    return bool(
        not line.strip()
        or HEADING.match(line)
        or line.startswith("```")
        or line.lstrip().startswith(">")
        or MARKER.match(line)
        or is_table(lines, i)
    )


def is_table(lines, i):
    return lines[i].lstrip().startswith("|") and i + 1 < len(lines) and bool(TABLE_RULE.match(lines[i + 1]))


def continues_list(lines, i, base):
    """Whether line I belongs to a list whose items start at indent BASE: deeper (an item's wrapped text or a nested
    list), the next item, or a blank line between two of those."""
    if i >= len(lines):
        return False
    line = lines[i]
    if not line.strip():
        return i + 1 < len(lines) and lines[i + 1].strip() != "" and continues_list(lines, i + 1, base)
    return indent_of(line) > base or bool(MARKER.match(line)) and indent_of(line) == base


def cells(line):
    """A table row's cells as the page shows them: an escaped pipe is a pipe."""
    return [cell.replace("\\|", "|") for cell in plandoc.cells(line)]


class Converter:
    def __init__(self):
        self.ids = {}
        self.toc = []

    def anchor(self, text):
        slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"
        self.ids[slug] = self.ids.get(slug, 0) + 1
        return slug if self.ids[slug] == 1 else f"{slug}-{self.ids[slug]}"

    def blocks(self, lines):
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif line.startswith("```"):
                end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("```")), len(lines))
                out.append(f"<pre><code>{html.escape(chr(10).join(lines[i + 1 : end]))}</code></pre>")
                i = end + 1
            elif HEADING.match(line):
                hashes, text = HEADING.match(line).groups()
                level, anchor = len(hashes), self.anchor(text)
                if level == 2:
                    self.toc.append((anchor, text))
                out.append(f'<h{level} id="{anchor}">{inline(text)}</h{level}>')
                i += 1
            elif is_table(lines, i):
                end = i + 2
                while end < len(lines) and lines[end].lstrip().startswith("|"):
                    end += 1
                out.append(self.table(lines[i], lines[i + 2 : end]))
                i = end
            elif line.lstrip().startswith(">"):
                end = i
                while end < len(lines) and lines[end].lstrip().startswith(">"):
                    end += 1
                quoted = [re.sub(r"^\s*> ?", "", quoted_line) for quoted_line in lines[i:end]]
                out.append(f"<blockquote>{self.blocks(quoted)}</blockquote>")
                i = end
            elif MARKER.match(line):
                end = i + 1
                while continues_list(lines, end, indent_of(line)):
                    end += 1
                out.append(self.list(lines[i:end]))
                i = end
            else:
                end = i + 1
                while end < len(lines) and not starts_block(lines, end):
                    end += 1
                # Lines that each start with a label ("Runs covered: …") are separate facts: keep their breaks.
                labelled = end - i > 1 and all(LABEL.match(part) for part in lines[i:end])
                joined = "<br>".join if labelled else " ".join
                out.append(f"<p>{joined(inline(part.strip()) for part in lines[i:end])}</p>")
                i = end
        return "\n".join(out)

    def table(self, header, rows):
        head = "".join(f"<th>{inline(cell)}</th>" for cell in cells(header))
        body = "".join("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in cells(row)) + "</tr>" for row in rows)
        return f'<div class="table"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def list(self, lines):
        base = indent_of(lines[0])
        ordered = MARKER.match(lines[0]).group(2)[0].isdigit()
        items = []
        for line in lines:
            marker = MARKER.match(line)
            if marker and indent_of(line) == base:
                items.append([marker.group(3)])
            elif items:
                items[-1].append(line)
        rendered = []
        for first, *rest in items:
            depth = min((indent_of(line) for line in rest if line.strip()), default=0)
            body = self.blocks([first] + [line[depth:] for line in rest])
            if body.startswith("<p>") and body.count("<p>") == 1:
                body = body[3:].replace("</p>", "", 1)
            rendered.append(f"<li>{body}</li>")
        tag = "ol" if ordered else "ul"
        return f"<{tag}>{''.join(rendered)}</{tag}>"


def retro_page(markdown, date, project):
    """The web page of the retro report MARKDOWN, of DATE, in PROJECT."""
    converter = Converter()
    lines = markdown.splitlines()
    if lines and HEADING.match(lines[0]) and HEADING.match(lines[0]).group(1) == "#":
        lines = lines[1:]  # the page's own heading replaces the report's
    body = converter.blocks(lines)
    toc = "".join(f'<li><a href="#{anchor}">{inline(text)}</a></li>' for anchor, text in converter.toc)
    return Template(TEMPLATE.read_text(encoding="utf-8")).substitute(
        title=html.escape(f"{project} retro {date}"), toc=toc, body=body
    )
