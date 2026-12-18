"""`hone issue-url`: an issue for the hone repository names nothing of the project it came from."""

from hone import issue
from support import TempHomeCase, git


class ProjectTracesTest(TempHomeCase):
    def setUp(self):
        super().setUp()
        self.repo = self.make_repo("shopfront")
        code = self.repo / "packages" / "coupons" / "coupon_rules.py"
        code.parent.mkdir(parents=True)
        code.write_text(
            'STATUS = "PLAN_DEFECT"  # as the PostgreSQL client says\n\n\n'
            "class CouponLedger:\n    def apply_coupon_limit(self):\n        pass\n",
            encoding="utf-8",
        )
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "pipeline.md").write_text("# also a file of hone\n", encoding="utf-8")
        (self.repo / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
        for own in (".claude/hone/architect.md", "plans/progress.md"):
            (self.repo / own).parent.mkdir(parents=True)
            (self.repo / own).write_text("hone's\n", encoding="utf-8")
        git("add", "-A", cwd=self.repo)
        git("commit", "-q", "-m", "coupons", cwd=self.repo)
        git("branch", "feat/coupon-limit", cwd=self.repo)

    def test_names_every_trace_of_the_project(self):
        text = (
            "# The reviewer misses a limit in shopfront\n"
            "**Evidence:** run 2026-12-17-1750 on feat/coupon-limit, in packages/coupons/coupon_rules.py and"
            " coupons/coupon_rules.py: `CouponLedger.apply_coupon_limit` on 2026-12-18.\n"
        )
        self.assertEqual(
            issue.project_traces(text, self.repo),
            [
                "a date or run id: 2026-12-17-1750",
                "a date or run id: 2026-12-18",
                "the repository's name: shopfront",
                "a branch: feat/coupon-limit",
                "a file: packages/coupons/coupon_rules.py",
                "a file: coupons/coupon_rules.py",
                "a symbol of its code: CouponLedger",
                "a symbol of its code: apply_coupon_limit",
            ],
        )

    def test_hones_own_files_and_words_and_general_terms_pass(self):
        text = (
            "# The architect's unchanged-checks compare with HEAD\n"
            "**Evidence:** 1 of 7 steps in a refactoring run of a PostgreSQL project needed an amendment.\n"
            "**Change:** skills/architect/SKILL.md and docs/pipeline.md: report `PLAN_DEFECT` and keep the project's"
            " CLAUDE.md, .claude/hone/architect.md and plans/progress.md as they are; a coupon limit is one example.\n"
        )
        self.assertEqual(issue.project_traces(text, self.repo), [])

    def test_outside_a_repository_only_dates_count(self):
        text = "# x\nrun 2026-12-17-1750 in shopfront, `CouponLedger`\n"
        self.assertEqual(issue.project_traces(text, self.tmp), ["a date or run id: 2026-12-17-1750"])

    def test_the_command_refuses_an_issue_that_names_the_project(self):
        result = self.hone("issue-url", cwd=self.repo, stdin="# Limits in shopfront\n**Problem:** `CouponLedger`\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("The issue is public, and it names this project.", result.stderr)
        self.assertIn("- the repository's name: shopfront\n- a symbol of its code: CouponLedger", result.stderr)
        self.assertEqual(result.stdout, "")
