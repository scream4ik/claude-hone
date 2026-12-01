"""Where hone keeps runs and audits: local repositories under ~/.hone, or orphan branches pushed to origin."""

from support import TempHomeCase, git, needs_orphan_worktrees

from hone import storage


class LocalStorageTest(TempHomeCase):
    def test_a_repository_of_its_own_under_home(self):
        repo = self.make_repo("shop")
        path = storage.ensure("archive", "local", repo)
        self.assertEqual(path.parent.parent, self.home / ".hone")
        self.assertTrue(path.parent.name.startswith("shop-"))
        self.assertEqual(path.name, "hone-archive")
        self.assertTrue((path / ".git").is_dir())

    def test_publish_commits_and_never_pushes(self):
        repo = self.make_repo()
        path = storage.ensure("audit", "local", repo)
        (path / "audit-2026-12-01.md").write_text("# Audit\n", encoding="utf-8")
        self.assertEqual(storage.publish("audit", "local", "audit: test", repo), (True, False))
        self.assertEqual(storage.publish("audit", "local", "audit: again", repo), (False, False))
        self.assertEqual(len(git("log", "--oneline", cwd=path).splitlines()), 1)

    def test_every_worktree_shares_one_store(self):
        repo = self.make_repo("shop")
        worktree = self.tmp / "shop-feature"
        git("worktree", "add", "-q", "-b", "feature", str(worktree), cwd=repo)
        self.assertEqual(storage.repo_key(repo), storage.repo_key(worktree))
        self.assertEqual(storage.repo_name(worktree), "shop")
        self.assertEqual(storage.ensure("archive", "local", repo), storage.ensure("archive", "local", worktree))

    def test_existing_does_not_create_a_store(self):
        repo = self.make_repo()
        self.assertIsNone(storage.existing("archive", "local", repo))
        path = storage.ensure("archive", "local", repo)
        self.assertEqual(storage.existing("archive", "local", repo), path)


@needs_orphan_worktrees
class BranchStorageTest(TempHomeCase):
    def test_an_orphan_branch_checked_out_beside_home_and_pushed(self):
        repo = self.make_repo("shop")
        origin = self.make_origin(repo)
        path = storage.ensure("archive", "branch", repo)
        self.assertEqual(path, self.home / "shop-hone-archive")
        (path / "runs").mkdir()
        (path / "runs" / "run.json").write_text("{}\n", encoding="utf-8")
        self.assertEqual(storage.publish("archive", "branch", "archive: test", repo), (True, True))
        self.assertIn("refs/heads/hone-archive", git("ls-remote", str(origin), cwd=repo))
        self.assertEqual(git("log", "--format=%an", "-1", cwd=path).strip(), "Test")

    def test_without_push_the_commit_waits_for_the_next_publish(self):
        repo = self.make_repo()
        origin = self.make_origin(repo)
        path = storage.ensure("archive", "branch", repo)
        (path / "a.md").write_text("a\n", encoding="utf-8")
        self.assertEqual(storage.publish("archive", "branch", "archive: a", repo, push_now=False), (True, False))
        self.assertNotIn("hone-archive", git("ls-remote", str(origin), cwd=repo))
        self.assertEqual(storage.publish("archive", "branch", "archive: b", repo), (False, True))
        self.assertIn("refs/heads/hone-archive", git("ls-remote", str(origin), cwd=repo))

    def test_a_new_clone_gets_the_store_from_origin(self):
        repo = self.make_repo("shop")
        origin = self.make_origin(repo)
        path = storage.ensure("archive", "branch", repo)
        (path / "a.md").write_text("a\n", encoding="utf-8")
        storage.publish("archive", "branch", "archive: a", repo)
        clone = self.tmp / "clone"
        git("clone", "-q", str(origin), str(clone), cwd=self.tmp)
        self.assertTrue((storage.existing("archive", "branch", clone) / "a.md").is_file())
