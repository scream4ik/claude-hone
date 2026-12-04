import json

from support import TempHomeCase

from hone import config


class ConfigTest(TempHomeCase):
    def write(self, repo, data):
        (repo / ".claude").mkdir(exist_ok=True)
        (repo / ".claude" / "hone.json").write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def test_without_a_file_the_repository_is_one_package(self):
        repo = self.make_repo("shop")
        self.assertEqual(
            config.load(repo),
            {
                "packages": [
                    {
                        "name": "shop",
                        "path": ".",
                        "skill": None,
                        "coder": "hone:coder",
                        "reviewer": "hone:code-reviewer",
                        "checks": {},
                    }
                ],
                "storage": "local",
                "meter": False,
            },
        )

    def test_fills_in_the_defaults(self):
        repo = self.make_repo()
        (repo / "api").mkdir()
        self.write(repo, {"packages": [{"name": "api", "path": "api", "reviewer": "money-reviewer"}], "storage": "branch"})
        cfg = config.load(repo)
        self.assertEqual((cfg["storage"], cfg["meter"]), ("branch", False))
        package = cfg["packages"][0]
        self.assertEqual(
            (package["coder"], package["reviewer"], package["skill"], package["checks"]),
            ("hone:coder", "money-reviewer", None, {}),
        )

    def test_reports_every_problem_at_once(self):
        repo = self.make_repo()
        self.write(
            repo,
            {
                "packages": [
                    {"name": "a", "path": "missing", "checks": {"tests": 1}},
                    {"name": "a", "path": "."},
                    {"path": ".", "colour": "red"},
                ],
                "storage": "cloud",
                "meter": "yes",
                "extra": 1,
            },
        )
        with self.assertRaises(config.ConfigError) as caught:
            config.load(repo)
        message = str(caught.exception)
        for part in (
            "storage must be one of local, branch",
            "meter must be true or false, not 'yes'",
            "unknown keys: extra",
            "'missing' is not a directory",
            "checks must map names to command strings",
            "'a' is used twice",
            "packages[2].name is required",
            "unknown keys: colour",
        ):
            self.assertIn(part, message)

    def test_rejects_invalid_json_and_empty_packages(self):
        repo = self.make_repo()
        self.write(repo, "{")
        with self.assertRaisesRegex(config.ConfigError, "not valid JSON"):
            config.load(repo)
        self.write(repo, {"packages": []})
        with self.assertRaisesRegex(config.ConfigError, "packages must be a non-empty list"):
            config.load(repo)

    def test_names_the_agents_and_skills_the_project_lacks(self):
        repo = self.make_repo()
        (repo / "api").mkdir()
        (repo / ".claude" / "agents").mkdir(parents=True)
        (repo / ".claude" / "agents" / "money-reviewer.md").write_text("---\nname: money-reviewer\n---\n", encoding="utf-8")
        self.write(
            repo,
            {"packages": [{"name": "api", "path": "api", "skill": "api", "coder": "api-coder", "reviewer": "money-reviewer"}]},
        )
        self.assertEqual(
            config.project_agents(repo),
            {"agent api-coder": False, "agent money-reviewer": True, "skill api": False},
        )
