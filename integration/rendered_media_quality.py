import hashlib
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.acceptance_browser_execution import run_browser_acceptance
from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteImageQuality
from app.panorama_rendered_quality import validate_panorama_media
from app.rendered_media_quality import assess_rendered_media
from app.source_function_inventory import inventory_digest
from app.website_validation import SiteValidationError
from integration.fixtures import approved_customer
from integration.support import IntegrationCase

approved = {"information_preserved": True, "display_quality_sufficient": True, "uncertain": False, "findings": []}


class RenderedMediaQualityCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.scope = self.application.app_context()
        self.scope.push()
        self.addCleanup(self.scope.pop)
        self.customer = approved_customer(1)
        scene = {"url": "https://example.invalid/room.xml", "faces": ["face-1"]}
        source = {"pages": [{"panoramas": [{"scenes": [scene]}]}]}
        identity = {"build_id": 1, "commit": "a" * 40, "sequence": 1}
        self.build = SimpleNamespace(customer_id=self.customer.id, review={"source": source, "function_execution": {"identity": identity}})
        image = BytesIO()
        Image.new("RGB", (64, 64), "white").save(image, format="PNG")
        self.images = [image.getvalue(), image.getvalue()]
        self.capture = {
            "scene": scene["url"],
            "phase": "zoom-max",
            "pose": {"yaw": 0, "pitch": 0, "hfov": 60},
            "sha256": hashlib.sha256(self.images[1]).hexdigest(),
        }
        self.context = {
            "publication": identity,
            "source_sha256": inventory_digest(source),
            "scene_sha256": inventory_digest(scene),
            "source_page": 0,
            "path": "index.html",
            "width": 390,
            "scene": scene["url"],
            "images": [self.capture],
        }

    def test_exact_rendered_inputs_reuse_review_and_changed_viewport_requires_a_new_review(self):
        with patch("app.rendered_media_quality.image_quality_call", return_value=approved) as model:
            receipt = assess_rendered_media(self.build, self.context, self.images)
            self.assertEqual(assess_rendered_media(self.build, self.context, self.images), receipt)
            self.assertEqual(model.call_count, 1)
            image = {**self.capture, "comparison": {"media_quality": receipt}}
            views = [{"width": 390, "panoramas": [{"images": [image]}]}]
            self.assertEqual(validate_panorama_media(self.build.review, self.customer.id, {"source_page": 0, "path": "index.html"}, views), 1)
            forged = deepcopy(views)
            forged[0]["width"] = 1440
            with self.assertRaises(ValueError):
                validate_panorama_media(self.build.review, self.customer.id, {"source_page": 0, "path": "index.html"}, forged)
            assess_rendered_media(self.build, {**self.context, "width": 1440}, self.images)
            self.assertEqual(model.call_count, 2)

    def test_failed_visible_quality_is_persisted_and_returns_correction_feedback_without_generating_media(self):
        result = {**approved, "display_quality_sufficient": False, "findings": ["Vergrößerte Beschriftung ist unlesbar"]}
        before = list(self.images)
        with patch("app.rendered_media_quality.image_quality_call", return_value=result) as model:
            with self.assertRaises(SiteValidationError) as error:
                assess_rendered_media(self.build, self.context, self.images)
            self.assertEqual(error.exception.feedback["issues"][0]["code"], "media-quality-failed")
            self.assertEqual(error.exception.feedback["issues"][0]["width"], 390)
            self.assertEqual(database.session.query(WebsiteImageQuality).filter_by(policy=1021).one().assessment["review"], result)
            self.assertNotIn("generate", model.call_args.kwargs)
            self.assertEqual(self.images, before)


class MediaAcceptanceFlowCases(TestCase):
    def test_a_media_quality_failure_schedules_the_next_pipeline_round(self):
        build = SimpleNamespace(review={"pipeline": {}, "source_function_policy": 1})
        issue = {"path": "tour.html", "code": "media-quality-failed", "width": 390}
        with (
            patch("app.acceptance_browser_execution.record_preview_check") as record,
            patch("app.acceptance_browser_execution.run_source_function_checks", side_effect=SiteValidationError({"issues": [issue]})),
            patch("app.acceptance_browser_execution.schedule_acceptance_correction") as correction,
        ):
            with self.assertRaises(JobDeferred) as error:
                run_browser_acceptance({"build_id": 1}, build, None, {}, "now")
            self.assertEqual(error.exception.reason, "ACCEPTANCE_CORRECTION_PENDING")
            correction.assert_called_once_with({"build_id": 1})
            self.assertTrue(any(call.args[1:4:2] == ("media_quality", "FAILED") for call in record.call_args_list))

    def test_media_acceptance_can_only_pass_after_browser_evidence(self):
        build = SimpleNamespace(review={"pipeline": {}, "source_function_policy": 1, "acceptance": {"checks": {}}})
        with (
            patch("app.acceptance_browser_execution.record_preview_check") as record,
            patch("app.acceptance_browser_execution.run_source_function_checks"),
            patch("app.acceptance_browser_execution.rendered_media_evidence", return_value={"viewports": [1440, 390]}) as evidence,
        ):
            run_browser_acceptance({}, build, None, {}, "now")
            evidence.assert_called_once_with(build, {})
            self.assertEqual(
                [(call.args[1], call.args[3]) for call in record.call_args_list],
                [("browser", "RUNNING"), ("browser", "PASSED"), ("media_quality", "PASSED")],
            )
