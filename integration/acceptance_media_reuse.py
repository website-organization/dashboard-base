from app.acceptance_contract import checks
from app.acceptance_report import acceptance_report, finish_check
from app.agent_errors import CodexUsageLimit
from app.build_progress import BuildProgress
from app.database import database
from app.generation_invalidation import invalidate_prepared_generation
from app.job_action_required import JobActionRequired
from app.models import WebsiteBuild
from app.source_browser_progress import current_browser_pages
from app.website_pipeline_state import initial_pipeline
from app.website_pipeline_unavailable import pipeline_provider_guard
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class AcceptanceMediaReuseCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.build.review = None
        database.session.commit()
        self.progress = BuildProgress({"build_id": self.build.id})

    def test_changed_media_preserves_candidate_findings_and_valid_code_checks_after_reload(self):
        report = acceptance_report({})
        for name in checks:
            report = finish_check(report, name, "PASSED", {})
        response = {"files": [{"path": "index.html", "content": "Own retained website"}], "delete": []}
        feedback = {"step": "browser", "issues": [{"path": "index.html", "code": "FUNCTION_TARGET_NOT_VISIBLE"}]}
        planning = {"pages": {"0": {"own": "Retained independent plan"}}}
        self.progress.save(
            "PREPARED", pipeline=initial_pipeline(), acceptance=report, response=response, feedback=feedback, function_planning=planning
        )
        invalidate_prepared_generation(self.progress)
        self.progress.save("PANORAMA_QUALITY")
        database.session.expire_all()
        saved = database.session.get(WebsiteBuild, self.build.id).review
        self.assertEqual(saved["response"], response)
        self.assertEqual(saved["feedback"], feedback)
        self.assertEqual(saved["function_planning"], planning)
        self.assertEqual(saved["acceptance"]["checks"]["lint"]["status"], "PASSED")
        self.assertEqual(saved["acceptance"]["checks"]["formatting"]["status"], "PASSED")
        for name in ("media", "content", "browser", "test_plan", "selective_build"):
            self.assertEqual(saved["acceptance"]["checks"][name]["status"], "PENDING")

    def test_external_provider_blockade_is_persisted_without_discarding_original_data(self):
        source = {"pages": [{"url": "https://source.example/", "text": ["Own original"]}]}
        self.progress.save("SOURCE_READY", pipeline=initial_pipeline(), source=source)
        with self.assertRaises(JobActionRequired), pipeline_provider_guard(self.progress):
            raise CodexUsageLimit("Own provider quota temporarily unavailable")
        database.session.expire_all()
        saved = database.session.get(WebsiteBuild, self.build.id).review
        self.assertEqual(saved["pipeline"]["status"], "BLOCKED")
        self.assertEqual(saved["pipeline"]["blocked_reason"], "CodexUsageLimit: Own provider quota temporarily unavailable")
        self.assertEqual(saved["source"], source)

    def test_browser_progress_counts_only_the_current_release_and_independent_plan(self):
        release = {"commit": "a" * 40, "sequence": 2, "source_tree": "b" * 40}
        plan = {"source_sha256": "c" * 64, "website_sha256": "d" * 64, "planner_sha256": "e" * 64}
        review = {
            "validated_release": release,
            "function_planning": plan,
            "function_execution": {"identity": {**release, **plan}, "pages": {"0": {"status": "PASSED"}}},
        }
        self.assertEqual(current_browser_pages(review), 1)
        for key in release:
            changed = {**review, "validated_release": {**release, key: 3 if key == "sequence" else "f" * 40}}
            self.assertEqual(current_browser_pages(changed), 0)
        for key in plan:
            changed = {**review, "function_planning": {**plan, key: "f" * 64}}
            self.assertEqual(current_browser_pages(changed), 0)
        self.assertEqual(current_browser_pages({"function_execution": review["function_execution"]}), 0)
        self.assertEqual(current_browser_pages({**review, "function_planning": {}}), 0)
