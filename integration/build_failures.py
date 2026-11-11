from app.agent_context import AgentRequestError
from app.database import database
from app.models import Job, Target, WebsiteBuild
from app.repository_publish import published_build
from integration.build_fixtures import ActualBuildCase


class ActualBuildFailureCases(ActualBuildCase):
    def test_failed_candidate_validation_never_saves_or_pushes_commit(self):
        candidates = []

        def failed_validation(commit):
            candidates.append(commit)
            raise ValueError("Own candidate validation failed")

        with self.repository() as repository, self.assertRaisesRegex(ValueError, "Own candidate validation failed"):
            self.publish(repository, validate=failed_validation)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        build = database.session.get(WebsiteBuild, self.payload["build_id"])
        self.assertEqual((build.status, build.commit_sha), ("PENDING", None))
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)

    def test_failed_candidate_persistence_never_pushes_commit(self):
        def failed_save(commit):
            self.assertEqual(len(commit), 40)
            raise ValueError("Own persistence failure")

        with self.repository() as repository, self.assertRaisesRegex(ValueError, "Own persistence failure"):
            self.publish(repository, save=failed_save)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        self.assertEqual(database.session.get(WebsiteBuild, self.payload["build_id"]).status, "PENDING")

    def test_consent_revocation_immediately_before_push_preserves_remote_and_candidate_history(self):
        candidates = []

        def save_then_revoke(commit):
            self.progress.save("COMMITTED", commit_sha=commit)
            candidates.append(commit)
            database.session.get(Target, self.customer.target_id).email_approved = False
            database.session.commit()

        with self.repository() as repository, self.assertRaises(AgentRequestError):
            self.publish(repository, save=save_then_revoke)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        build = database.session.get(WebsiteBuild, self.payload["build_id"])
        self.assertEqual((build.status, build.commit_sha), ("COMMITTED", candidates[0]))
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)

    def test_concurrent_identical_marker_is_recovered_after_fetch_without_second_push(self):
        commits = []

        def complete_other_worker():
            self.progress.verify()
            if not commits:
                (self.seed / "all_websites" / self.customer.slug / "index.html").write_text("Own concurrent completed website")
                commits.append(self.commit_seed("Own concurrent completed build", self.progress.marker))

        with self.repository() as repository:
            commit = self.publish(repository, before=complete_other_worker)
            self.assertEqual(published_build(repository, self.progress.marker), commit)
        self.assertEqual(commits, [commit])
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), commit)
        self.assertEqual(self.remote_content("all_websites/" + self.customer.slug + "/index.html"), "Own concurrent completed website")
        self.assertEqual(database.session.get(WebsiteBuild, self.payload["build_id"]).status, "PENDING")
