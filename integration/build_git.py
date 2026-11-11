from app.agent_files import AgentFileError
from app.database import database
from app.models import WebsiteBuild
from app.repository_publish import WebsiteRepositoryConflict, published_build
from integration.build_fixtures import ActualBuildCase


class ActualBuildGitCases(ActualBuildCase):
    def test_actual_build_push_changes_only_owned_website_and_recovers_same_marker(self):
        own = "all_websites/" + self.customer.slug + "/index.html"
        foreign = self.remote_content("all_websites/own-unrelated/index.html")
        shared = self.remote_content("shared/keep.txt")
        with self.repository() as repository:
            commit = self.publish(repository)
            changed = self.source.git(self.source.remote, "diff", self.source.before, commit, "--name-only").splitlines()
            self.assertEqual(changed, [own])
            self.assertEqual(published_build(repository, self.progress.marker), commit)
            self.assertEqual(self.publish(repository), commit)
            self.assertEqual((repository.root / "dist" / self.customer.slug / "index.html").read_text(), "Own generated website")
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), commit)
        self.assertEqual(self.remote_content(own), "Own generated website")
        self.assertEqual(self.remote_content("all_websites/own-unrelated/index.html"), foreign)
        self.assertEqual(self.remote_content("shared/keep.txt"), shared)
        self.assertEqual(database.session.get(WebsiteBuild, self.payload["build_id"]).commit_sha, commit)
        with self.repository(changed=False) as repository:
            self.assertEqual(published_build(repository, self.progress.marker), commit)
            self.assertEqual(self.publish(repository), commit)

    def test_empty_build_does_not_create_commit_or_claim_publication(self):
        with self.repository(changed=False) as repository, self.assertRaises(WebsiteRepositoryConflict):
            self.publish(repository)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        self.assertIsNone(database.session.get(WebsiteBuild, self.payload["build_id"]).commit_sha)

    def test_foreign_tracked_untracked_and_staged_changes_fail_before_commit(self):
        for path, staged in [("shared/keep.txt", False), ("foreign-new.txt", False), ("shared/keep.txt", True)]:
            with self.subTest(path=path, staged=staged), self.repository() as repository:
                (repository.root / path).write_text("Own forbidden fixture change")
                if staged:
                    repository.git("add", "--", path)
                with self.assertRaises(AgentFileError):
                    self.publish(repository)
                self.assertEqual(repository.git("rev-parse", "HEAD"), self.source.before)
                self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)

    def test_duplicate_build_markers_are_not_treated_as_idempotent_success(self):
        own = self.seed / "all_websites" / self.customer.slug / "index.html"
        for version in [1, 2]:
            own.write_text("Own already published version " + str(version))
            self.commit_seed("Own conflicting marker fixture " + str(version), self.progress.marker)
        before = self.source.git(self.source.remote, "rev-parse", "main")
        with self.repository() as repository, self.assertRaises(WebsiteRepositoryConflict):
            self.publish(repository)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), before)

    def test_published_marker_with_foreign_path_is_rejected(self):
        (self.seed / "shared/keep.txt").write_text("Own foreign marker fixture")
        before = self.commit_seed("Own incorrectly scoped marker", self.progress.marker)
        with self.repository() as repository, self.assertRaises(AgentFileError):
            self.publish(repository)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), before)

    def test_invalid_marker_formats_are_rejected_before_git_history_lookup(self):
        with self.repository(changed=False) as repository:
            for marker in ["", "Website-Build: 0/" + "a" * 32, "Website-Build: 1/" + "a" * 31, "Website-Build: 1/" + "A" * 32]:
                with self.subTest(marker=marker), self.assertRaises(ValueError):
                    published_build(repository, marker)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
