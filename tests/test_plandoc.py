"""The Markdown of the run's files: how a table row splits into cells."""

import unittest

from hone import plandoc


class CellsTest(unittest.TestCase):
    def test_splits_a_row_at_its_pipes(self):
        self.assertEqual(plandoc.cells("| S1 | 1 | done |"), ["S1", "1", "done"])
        self.assertEqual(plandoc.cells("| CL-1 | a typo | |"), ["CL-1", "a typo", ""])
        self.assertEqual(plandoc.cells("S1 | 1 | done"), ["S1", "1", "done"])  # the outer pipes are optional
        self.assertEqual(plandoc.cells("|----|:--:|"), ["----", ":--:"])
        self.assertEqual(plandoc.cells(""), [])

    def test_a_pipe_in_code_or_escaped_stays_in_its_cell(self):
        row = "| CL-2 | dashboard | `detail === null || detail.closed` reads twice | open |"
        self.assertEqual(plandoc.cells(row)[2:], ["`detail === null || detail.closed` reads twice", "open"])
        self.assertEqual(plandoc.cells(r"| a \| b | c |"), [r"a \| b", "c"])
        self.assertEqual(plandoc.cells("| ``x ` | y`` | z |"), ["``x ` | y``", "z"])  # a span of two backticks

    def test_a_backtick_that_no_span_closes_is_text(self):
        self.assertEqual(plandoc.cells("| it's `x | open |"), ["it's `x", "open"])


if __name__ == "__main__":
    unittest.main()
