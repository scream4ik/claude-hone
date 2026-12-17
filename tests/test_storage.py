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

    def test_repositories_of_the_same_name_keep_apart_and_record_where_they_are(self):
        for parent in ("work", "oss"):
            (self.tmp / parent).mkdir()
        work, oss = self.make_repo("work/shop"), self.make_repo("oss/shop")
        work_store, oss_store = storage.ensure("archive", "local", work), storage.ensure("archive", "local", oss)
        self.assertNotEqual(work_store, oss_store)
        self.assertEqual(storage.recorded_repository(work_store.parent), work / ".git")
        self.assertEqual(storage.recorded_repository(oss_store.parent), oss / ".git")


class GitErrorTest(TempHomeCase):
    def test_leaves_out_the_macos_developer_tools_warning(self):
        noise = (
            "git: error: couldn't create cache file '/var/folders/x/T/xcrun_db-Ab12' (errno=Operation not permitted)\n"
        )
        stderr = noise + "fatal: '/home/me/shop-hone-audit' already exists\n" + noise
        self.assertEqual(storage.XCRUN_NOISE.sub("", stderr), "fatal: '/home/me/shop-hone-audit' already exists\n")
        with self.assertRaises(storage.GitError) as failed:
            storage.git("rev-parse", "--verify", "no-such-ref", cwd=self.make_repo())
        self.assertNotIn("xcrun_db", str(failed.exception))


@needs_orphan_worktrees
class BranchStorageTest(TempHomeCase):
    def test_repositories_of_the_same_name_get_checkouts_of_their_own(self):
        for parent in ("work", "oss"):
            (self.tmp / parent).mkdir()
        work, oss = self.make_repo("work/shop"), self.make_repo("oss/shop")
        self.make_origin(work)
        (self.tmp / "oss-origin").mkdir()
        bare = self.tmp / "oss-origin" / "shop.git"
        git("init", "-q", "--bare", str(bare), cwd=self.tmp)
        git("remote", "add", "origin", str(bare), cwd=oss)
        first, second = storage.ensure("audit", "branch", work), storage.ensure("audit", "branch", oss)
        self.assertEqual(first, self.home / "shop-hone-audit")
        self.assertEqual(second, self.home / f"{storage.repo_key(oss)}-hone-audit")
        self.assertEqual(storage.ensure("audit", "branch", oss), second)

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
