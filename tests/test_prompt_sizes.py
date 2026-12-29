"""The size of hone's prompt files: each has a ceiling, so that a prompt grows only when its pull request says why.

A longer prompt makes each of its rules easier to miss, and every agent that reads it pays for it. CONTRIBUTING.md,
"Conventions", says when to cut and when to raise a ceiling.
"""

import unittest

from support import ROOT

# Every file an agent reads as instructions. The docs left out are for people.
PROMPTS = ("skills/*/SKILL.md", "agents/*.md", "briefs/*.md", "docs/*.md")
FOR_PEOPLE = {"docs/custom-agents.md", "docs/example-retro.md", "docs/storage.md"}
CEILINGS = {
    "agents/code-reviewer.md": 1854,
    "agents/coder.md": 332,
    "agents/plan-arbiter.md": 2043,
    "briefs/coder-reply.md": 226,
    "briefs/collateral.md": 174,
    "briefs/extra-step.md": 171,
    "briefs/fix-resumed.md": 338,
    "briefs/fix.md": 370,
    "briefs/gate-reply.md": 198,
    "briefs/gate.md": 294,
    "briefs/implement.md": 1096,
    "briefs/review-again.md": 429,
    "briefs/review-reply.md": 402,
    "briefs/review.md": 621,
    "briefs/wrong-code.md": 126,
    "docs/adding-steps.md": 744,
    "docs/overview-format.md": 944,
    "docs/package-skill-format.md": 569,
    "docs/pipeline.md": 2433,
    "skills/architect/SKILL.md": 4217,
    "skills/audit/SKILL.md": 2452,
    "skills/development/SKILL.md": 4756,
    "skills/doctor/SKILL.md": 633,
    "skills/init/SKILL.md": 1873,
    "skills/requirements/SKILL.md": 4249,
    "skills/retro/SKILL.md": 4469,
}


def prompt_files():
    paths = {path.relative_to(ROOT).as_posix() for pattern in PROMPTS for path in ROOT.glob(pattern)}
    return sorted(paths - FOR_PEOPLE)


class PromptSizesTest(unittest.TestCase):
    def test_every_prompt_file_has_a_ceiling_and_every_ceiling_a_file(self):
        self.assertEqual(prompt_files(), sorted(CEILINGS), "add the new file to CEILINGS, or remove the old one")

    def test_no_prompt_file_is_over_its_ceiling(self):
        for name, ceiling in CEILINGS.items():
            with self.subTest(name):
                words = len((ROOT / name).read_text(encoding="utf-8").split())
                self.assertLessEqual(
                    words,
                    ceiling,
                    f"{name} has {words} words, its ceiling is {ceiling}. Cut text that is no longer needed, or raise"
                    " the ceiling here and say why in the pull request (CONTRIBUTING.md, Conventions).",
                )


if __name__ == "__main__":
    unittest.main()
