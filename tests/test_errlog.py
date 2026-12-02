"""hone's error log: what the hooks and `hone auto` record instead of failing."""

import json
from unittest import mock

from support import TempHomeCase

from hone import errlog


def raised(message):
    try:
        raise ValueError(message)
    except ValueError as error:
        return error


class ErrorLogTest(TempHomeCase):
    def test_records_the_error_with_its_source_project_and_place(self):
        errlog.record("hook log_subagent", raised("boom"), project="/work/shop")
        [entry] = errlog.read()
        self.assertEqual(entry["source"], "hook log_subagent")
        self.assertEqual(entry["project"], "/work/shop")
        self.assertEqual(entry["error"], "ValueError: boom")
        self.assertRegex(entry["where"], r"^test_errlog\.py:\d+$")
        self.assertEqual(errlog.log_path(), self.home / ".hone" / "errors.log")

    def test_skips_lines_that_are_not_entries(self):
        path = errlog.log_path()
        path.parent.mkdir()
        path.write_text('not json\n["a list"]\n{"source": "hone auto"}\n', encoding="utf-8")
        self.assertEqual(errlog.read(), [{"source": "hone auto"}])

    def test_stays_under_its_size_by_dropping_the_older_half(self):
        with mock.patch.object(errlog, "MAX_BYTES", 4000):
            for n in range(60):
                errlog.record("hone auto", raised(f"error {n}"), project="/work/shop")
        entries = errlog.read()
        self.assertLessEqual(errlog.log_path().stat().st_size, 4000)
        self.assertEqual(entries[-1]["error"], "ValueError: error 59")
        self.assertNotIn("ValueError: error 0", [entry["error"] for entry in entries])
        self.assertTrue(all(json.loads(line) for line in errlog.log_path().read_text(encoding="utf-8").splitlines()))

    def test_cuts_a_long_message(self):
        errlog.record("hone auto", raised("x" * 2000))
        self.assertEqual(len(errlog.read()[0]["error"]), errlog.MAX_MESSAGE)

    def test_never_raises(self):
        (self.home / ".hone").write_text("a file where the folder should be", encoding="utf-8")
        errlog.record("hone auto", raised("lost"))
        self.assertEqual(errlog.read(), [])
