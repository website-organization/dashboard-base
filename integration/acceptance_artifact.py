from unittest.mock import patch

from app.acceptance_browser_execution import run_browser_acceptance
from app.acceptance_gate import acceptance_gate_error
from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_report import acceptance_report, finish_check
from app.database import database
from app.job_acceptance_plan import job_acceptance_plan
from app.job_deferred import JobDeferred
from app.job_retry import prepare_build_retry
from app.models import Customer, Job, WebsiteBuild
from app.source_function_scope import page_function_files
from app.website_build_commit import commit_generated_website
from app.website_pipeline_state import initial_pipeline
from app.website_preview import PreviewUnavailable
from app.website_validation import SiteValidationError
from integration.preview_release_fixtures import PreviewReleaseCase


class AcceptanceArtifactCases(PreviewReleaseCase):
    def test_test_plan_is_created_before_checks_and_bound_to_the_exact_artifact(self):
        report = acceptance_report({})
        source = {"pages": [{"url": "https://example.org/", "text": ["Own isolated source"]}]}
        self.progress.save("PREPARED", source=source, pipeline=initial_pipeline(), acceptance=report)
        observations = []

        def plan(progress, workspace, components):
            self.assertNotIn("validated_artifact", progress.state)
            self.assertNotEqual(progress.state["acceptance"]["checks"]["selective_build"]["status"], "PASSED")
            self.assertTrue(workspace.site.joinpath("index.html").is_file())
            material = next(entry for entry in page_function_files(workspace, "index.html") if entry["path"] == "index.html")
            self.assertIn("content", material)
            self.assertNotIn("built", material)
            observations.append(True)
            progress.save("FUNCTIONS_PLANNED", function_planning={"complete": True, "pages": {"0": {"cases": []}}})

        with self.repository(changed=False) as repository, patch("app.acceptance_release_plan.prepare_source_function_plans", side_effect=plan):
            prepare_release_plan(self.progress, repository)
            report = acceptance_report(self.progress.state)
            for name in ("formatting", "media", "static_media_references", "lint", "content"):
                report = finish_check(report, name, "PASSED", {})
            self.progress.save("CHECKING", acceptance=report)
            commit = commit_generated_website(self.progress, repository)
            commit_generated_website(self.progress, repository)
            self.assertEqual(len(observations), 1)
            state = self.progress.state
            self.assertEqual(state["acceptance"]["plan"]["identity"]["artifact"]["commit"], commit)
            self.assertEqual(state["acceptance"]["checks"]["test_plan"]["status"], "PASSED")
            archived = job_acceptance_plan({"acceptance": {"plan": state["acceptance"]["plan"]}})
            self.assertEqual(archived["pages"][0]["path"], "index.html")
            self.assertEqual(archived["pages"][0]["cases"], [])
            publication = state["validated_release"]
            report = acceptance_report(state)
            for name in report["checks"]:
                report = finish_check(report, name, "PASSED", publication)
            self.progress.save("ACCEPTANCE", acceptance=report)
            build = database.session.get(WebsiteBuild, self.progress.build_id)
            self.assertIsNone(acceptance_gate_error(build, publication))
            self.progress.save("ACCEPTANCE", validated_artifact={"identity": publication, "files": {"index.html": "changed"}})
            self.assertIsNotNone(acceptance_gate_error(build, publication))

    def test_missing_function_policy_cannot_become_success_without_browser_execution(self):
        self.progress.save("PREPARED", pipeline=initial_pipeline(), acceptance=acceptance_report({}))
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        customer = database.session.get(Customer, build.customer_id)
        publication = {"commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
        with patch("app.acceptance_browser_execution.run_source_function_checks") as browser, self.assertRaises(PreviewUnavailable):
            run_browser_acceptance({"build_id": build.id}, build, customer, publication, "2026-11-26T12:00:00+00:00")
        browser.assert_not_called()
        self.assertEqual(build.review["acceptance"]["checks"]["browser"]["status"], "FAILED")

    def test_explicit_browser_retry_preserves_completed_pages_and_resets_only_unfinished_attempts(self):
        evidence = {"0": {"own": "Completed browser evidence"}}
        execution = {"pages": evidence, "attempts": {"0": 1, "1": 2}, "current": None, "last_failure": {"path": "page-1.html"}}
        self.progress.save("PUSHED", pipeline=initial_pipeline(), function_execution=execution)
        job = database.session.get(Job, self.job_id)
        job.kind, job.payload = "PREVIEW", {"build_id": self.progress.build_id}
        database.session.flush()
        prepare_build_retry(job)
        database.session.commit()
        database.session.expire_all()
        saved = database.session.get(WebsiteBuild, self.progress.build_id).review["function_execution"]
        self.assertEqual(saved["pages"], evidence)
        self.assertEqual(saved["attempts"], {"0": 1, "1": 0})
        self.assertIsNone(saved["current"])

    def test_actual_browser_failure_defers_preview_after_queuing_the_correction(self):
        self.progress.save("PUSHED", pipeline=initial_pipeline(), acceptance=acceptance_report({}), source_function_policy=1)
        self.progress.save(
            "PUSHED",
            function_planning={"pages": {"0": {"own": "valid"}, "1": {"own": "failed"}}, "page_inputs": {"0": "a", "1": "b"}, "complete": True},
            function_execution={"failures": {"1": {"path": "page-1.html", "code": "FUNCTION_TARGET_NOT_VISIBLE"}}, "pages": {"0": {"own": "valid"}}},
        )
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        customer = database.session.get(Customer, build.customer_id)
        publication = {"commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
        failure = SiteValidationError({"step": "browser", "issues": [{"path": "index.html", "code": "FUNCTION_TEXT_CLIPPED"}]})
        with patch("app.acceptance_browser_execution.run_source_function_checks", side_effect=failure), self.assertRaises(JobDeferred) as waiting:
            run_browser_acceptance({"build_id": build.id}, build, customer, publication, "2026-11-26T12:00:00+00:00")
        self.assertEqual(waiting.exception.reason, "ACCEPTANCE_CORRECTION_PENDING")
        self.assertEqual(build.review["pipeline"]["round"], 2)
        self.assertEqual(set(build.review["function_planning"]["pages"]), {"0"})
        self.assertEqual(set(build.review["function_execution"]["pages"]), {"0"})
        self.assertEqual(build.review["function_execution"]["failures"], {})
        self.assertIn("1", build.review["function_planning_corrections"])
        self.assertEqual(build.review["function_planning_previous"]["1"], {"own": "failed"})
        key = f"acceptance-correction:{build.id}:2"
        self.assertEqual(database.session.query(Job).filter_by(deduplication_key=key).count(), 1)
