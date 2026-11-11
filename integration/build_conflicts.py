from contextlib import contextmanager

from app.build_fencing import build_publication_guard
from app.repository_publish import WebsiteRepositoryConflict
from app.runner_commands import RunnerCommandError
from integration.build_fixtures import ActualBuildCase


class ActualBuildConflictCases(ActualBuildCase):
    def test_actual_foreign_remote_advance_rebases_and_runs_prepare_and_lint(self):
        with self.repository() as repository:
            (self.seed / "shared/keep.txt").write_text("Own concurrent shared change")
            remote = self.commit_seed("Own parallel shared change")
            commit = self.publish(repository)
            events = (repository.root / ".fixture-events").read_text().splitlines()
            self.assertIn("setup", events)
            self.assertIn("lint:" + remote, events)
            self.assertEqual(events.count("setup"), 1)
            self.assertEqual(repository.git("rev-parse", "HEAD^"), remote)
            self.assertEqual(repository.git("rev-parse", "HEAD"), commit)
        self.assertEqual(self.remote_content("shared/keep.txt"), "Own concurrent shared change")
        self.assertEqual(self.remote_content("all_websites/" + self.customer.slug + "/index.html"), "Own generated website")

    def test_concurrent_change_to_same_website_never_gets_overwritten(self):
        with self.repository() as repository:
            (self.seed / "all_websites" / self.customer.slug / "index.html").write_text("Own concurrent website")
            before = self.commit_seed("Own parallel website change")
            with self.assertRaises(WebsiteRepositoryConflict):
                self.publish(repository)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), before)
        self.assertEqual(self.remote_content("all_websites/" + self.customer.slug + "/index.html"), "Own concurrent website")

    def test_remote_history_reset_is_detected_before_publication(self):
        with self.repository() as repository:
            self.source.git(self.seed, "checkout", "--orphan", "own-replaced-main")
            self.source.git(self.seed, "add", "-A")
            self.source.git(self.seed, "commit", "--quiet", "-m", "Own replaced main fixture")
            self.source.git(self.seed, "push", "--quiet", "--force", "origin", "HEAD:main")
            before = self.source.git(self.source.remote, "rev-parse", "main")
            with self.assertRaises((WebsiteRepositoryConflict, RunnerCommandError)):
                self.publish(repository)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), before)

    def test_actual_non_fast_forward_retry_preserves_concurrent_shared_change(self):
        attempts = []

        @contextmanager
        def competing():
            with build_publication_guard(self.progress):
                attempts.append(True)
                if len(attempts) == 1:
                    (self.seed / "shared/keep.txt").write_text("Own change immediately before push")
                    self.commit_seed("Own race fixture")
                yield

        with self.repository() as repository:
            commit = self.publish(repository, guard=competing)
        self.assertEqual(len(attempts), 2)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), commit)
        self.assertEqual(self.remote_content("shared/keep.txt"), "Own change immediately before push")

    def test_continuous_real_push_conflicts_stop_after_three_attempts(self):
        attempts = []

        @contextmanager
        def competing():
            with build_publication_guard(self.progress):
                attempts.append(True)
                (self.seed / "shared/keep.txt").write_text("Own competing generation " + str(len(attempts)))
                self.commit_seed("Own competing race " + str(len(attempts)))
                yield

        with self.repository() as repository, self.assertRaises(RunnerCommandError):
            self.publish(repository, guard=competing)
        self.assertEqual(len(attempts), 3)
        self.assertEqual(self.remote_content("shared/keep.txt"), "Own competing generation 3")
        self.assertEqual(self.remote_content("all_websites/" + self.customer.slug + "/index.html"), "Own source")
