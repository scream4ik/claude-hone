"""A retro report as a web page: the markdown converter and the page around it."""

import re
import unittest

from hone.page import TEMPLATE, retro_page
from support import ROOT

REPORT = """# Retro 2026-12-01

Runs covered: 2026-12-01-1105-add-notes, 2026-12-01-1210-fix-rounding
Audit covered: none

## Metrics

| Run | Blocking |
|-----|---------:|
| 2026-12-01-1105-add-notes | 2 |
| `a || b` and x \\| y | 0 |

## Proposals

### R-1: assert expected exceptions

- **Problem:** a test catches the error and asserts
  nothing, so it passes when the code is wrong.
- **Evidence:**
  - add-notes, S1: "sits in `try: ... except <Error>: pass`"
  - fix-rounding, S2: "asserts nothing"
- **Words:** +15 / −0.

```
- A test of an expected error uses `assertRaises(<Error>)`.
```

> A <script>alert(1)</script> quoted from a report.

See [the pipeline](https://github.com/scream4ik/claude-hone) and [nothing](javascript:alert(1)).

## Proposals
"""


class RetroPageTest(unittest.TestCase):
    def setUp(self):
        self.page = retro_page(REPORT, "2026-12-01", "shop")

    def test_names_the_page_after_the_project_and_the_date(self):
        self.assertIn("<title>shop retro 2026-12-01</title>", self.page)
        self.assertIn("<h1>shop retro 2026-12-01</h1>", self.page)
        self.assertNotIn("<h1>Retro 2026-12-01</h1>", self.page)  # the report's own heading gives way

    def test_indexes_the_sections_with_unique_anchors(self):
        self.assertEqual(re.findall(r'<li><a href="#([^"]+)">', self.page), ["metrics", "proposals", "proposals-2"])
        self.assertIn('<h3 id="r-1-assert-expected-exceptions">', self.page)

    def test_keeps_labelled_lines_apart(self):
        self.assertIn("2026-12-01-1210-fix-rounding<br>Audit covered: none</p>", self.page)

    def test_renders_tables_and_nested_lists_with_wrapped_items(self):
        self.assertIn("<th>Run</th><th>Blocking</th>", self.page)
        self.assertIn("<td>2026-12-01-1105-add-notes</td><td>2</td>", self.page)
        self.assertIn("<td><code>a || b</code> and x | y</td><td>0</td>", self.page)
        self.assertIn(
            "<li><strong>Problem:</strong> a test catches the error and asserts nothing, so it passes when the code is"
            " wrong.</li>",
            self.page,
        )
        self.assertIn('<li>add-notes, S1: "sits in <code>try: ... except &lt;Error&gt;: pass</code>"</li>', self.page)
        self.assertIn("<li><strong>Words:</strong> +15 / −0.</li></ul>", self.page)

    def test_escapes_everything_it_does_not_mark_up(self):
        self.assertNotIn("<script>", self.page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", self.page)
        self.assertIn(
            "<pre><code>- A test of an expected error uses `assertRaises(&lt;Error&gt;)`.</code></pre>", self.page
        )
        self.assertIn('<a href="https://github.com/scream4ik/claude-hone">the pipeline</a>', self.page)
        self.assertNotIn('href="javascript:', self.page)

    def test_the_page_loads_nothing_from_elsewhere(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(TEMPLATE, ROOT / "templates" / "retro.html")
        self.assertNotRegex(template, r"https?://|<script|<link|@import|url\(")
