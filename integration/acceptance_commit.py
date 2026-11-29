from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.job_retry import prepare_build_retry
from app.models import Job, WebsiteBuild
from app.website_build_commit import commit_generated_website
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from integration.preview_release_fixtures import PreviewReleaseCase


class AcceptanceCommitCases(PreviewReleaseCase):
    def test_retry_preserves_captured_source_plans_and_generated_files_in_database(self):
        source = {"pages": [{"url": "https://example.org/", "text": ["Own captured source"]}]}
        response = {"files": [{"path": "index.html", "content": "Own generated website"}], "delete": []}
        resources = {"policy": 1, "responses": {"own": {"sha256": "a" * 64}}}
        self.progress.save(
            "SOURCE_REVIEW",
            pipeline=initial_pipeline(),
            source=source,
            response=response,
            original_resources=resources,
            source_review="Own source provider is temporarily unavailable",
        )
        before = self.progress.state
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        prepare_build_retry(database.session.get(Job, self.job_id))
        database.session.commit()
        database.session.expire_all()
        self.assertEqual(build.status, "REPAIR_PENDING")
        self.assertEqual(build.review["source"], source)
        self.assertEqual(build.review["response"], response)
        self.assertEqual(build.review["original_resources"], resources)
        self.assertEqual(build.review["request"], before["request"])
        self.assertEqual(build.review["token"], before["token"])
        self.assertEqual(build.review["pipeline"]["round"], 2)

    def test_rechecking_unchanged_website_builds_exact_existing_commit_without_artificial_git_change(self):
        self.progress.save("PREPARED", pipeline=initial_pipeline())
        pipeline_phase(self.progress, 4)
        with self.repository(changed=False) as repository:
            before = repository.git("rev-parse", "origin/main")
            commit = commit_generated_website(self.progress, repository)
            self.assertEqual(commit, before)
            self.assertEqual(repository.git("rev-parse", "origin/main"), before)
            self.assertEqual(repository.git("status", "--porcelain", "--", f"all_websites/{repository.slug}"), "")
            self.assertEqual(self.progress.state["validated_release"]["commit"], before)
            self.assertEqual(self.progress.state["checks"]["selective_build"], "PASSED")
            self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).commit_sha, before)

    def test_interrupted_validation_restores_the_exact_candidate_commit_in_a_new_checkout(self):
        self.progress.save("PREPARED", pipeline=initial_pipeline(), function_planning={"pages": {"0": {"own": "Persisted partial plan"}}})
        with self.repository() as repository:
            original_remote = repository.git("rev-parse", "origin/main")
            with patch("app.website_build_commit.check_release", side_effect=RuntimeError("Own interrupted plan")), self.assertRaises(RuntimeError):
                commit_generated_website(self.progress, repository)
            candidate = self.progress.state["candidate_commit"]["commit"]
            self.assertEqual(repository.git("rev-parse", "origin/main"), original_remote)
        database.session.expire_all()
        resumed = BuildProgress(self.payload)
        with self.repository() as repository:
            commit = commit_generated_website(resumed, repository)
            self.assertEqual(commit, candidate)
            self.assertEqual(repository.git("rev-parse", "origin/main"), candidate)
            self.assertEqual(resumed.state["function_planning"]["pages"]["0"], {"own": "Persisted partial plan"})
            self.assertEqual(resumed.state["validated_release"]["commit"], candidate)

    def test_changed_candidate_files_create_a_new_commit_instead_of_restoring_stale_code(self):
        self.progress.save("PREPARED", pipeline=initial_pipeline())
        with self.repository() as repository:
            with patch("app.website_build_commit.check_release", side_effect=RuntimeError("Own interrupted plan")), self.assertRaises(RuntimeError):
                commit_generated_website(self.progress, repository)
            candidate = self.progress.state["candidate_commit"]["commit"]
        resumed = BuildProgress(self.payload)
        with self.repository() as repository:
            repository.site.joinpath("index.html").write_text("<p>Own newer corrected candidate</p>")
            commit = commit_generated_website(resumed, repository)
            self.assertNotEqual(commit, candidate)
            self.assertEqual(repository.git("rev-parse", "origin/main"), commit)
            self.assertEqual(resumed.state["candidate_commit"]["commit"], commit)
