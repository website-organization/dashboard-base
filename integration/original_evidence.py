from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Job, WebsiteOriginalCatalogue, WebsiteOriginalView, WebsiteRebuildPlan
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_audit_execution import prepare_original_audit
from app.source_preservation import SourceFunctionUnavailable
from integration.fixtures import actors
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class OriginalEvidenceCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, _, self.responses = original_audit_fixture(self)
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        proof = original_audit_proof(self.progress, self.responses)
        publish_original_audit_proof(self.progress, self.responses, proof)
        prepare_original_audit(self.progress)
        self.job = Job(kind="BUILD", payload={"build_id": self.build.id}, deduplication_key="own-original-evidence")
        database.session.add(self.job)
        database.session.commit()
        admin, freelancer = actors()
        self.admin = self.application.test_client()
        self.freelancer = self.application.test_client()
        for client, user, password in [
            (self.admin, admin, "Own-Integration-Password!"),
            (self.freelancer, freelancer, "Own-Freelancer-Password!"),
        ]:
            self.assertEqual(client.post("/api/login", json={"username": user.username, "password": password}).status_code, 200)
        self.path = "/api/jobs/" + str(self.job.id) + "/originals"

    def test_saved_original_metadata_and_images_are_admin_only_and_do_not_expose_private_build_state(self):
        for suffix in ["", "/0", "/0/1440.jpg"]:
            self.assertEqual(self.client.get(self.path + suffix).status_code, 401)
            self.assertEqual(self.freelancer.get(self.path + suffix).status_code, 403)
        response = self.admin.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json["total"], response.json["captured_pages"]), (1, 1))
        self.assertFalse(response.json["inventory_approved"])
        detail = self.admin.get(self.path + "/0")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual([view["width"] for view in detail.json["views"]], [1440, 390])
        self.assertNotIn("token", detail.json)
        self.assertIsNone(detail.json["panorama_quality"])
        image = self.admin.get(self.path + "/0/1440.jpg")
        row = database.session.query(WebsiteOriginalView).filter_by(build_id=self.build.id, width=1440).one()
        self.assertEqual(image.data, row.screenshot)
        self.assertEqual(image.mimetype, "image/jpeg")
        self.assertEqual(image.headers["Cache-Control"], "no-store")

    def test_missing_and_stale_original_views_are_never_replaced_by_other_saved_evidence(self):
        self.assertEqual(self.admin.get(self.path + "/1").status_code, 404)
        self.assertEqual(self.admin.get(self.path + "/0/999.jpg").status_code, 404)
        self.assertEqual(self.admin.get(self.path + "?page_size=999").status_code, 400)
        row = database.session.query(WebsiteOriginalView).filter_by(build_id=self.build.id, width=390).one()
        database.session.delete(row)
        database.session.commit()
        self.assertFalse(self.admin.get(self.path).json["items"][0]["captured"])
        self.assertEqual(self.admin.get(self.path + "/0").status_code, 409)
        self.assertEqual(self.admin.get(self.path + "/0/390.jpg").status_code, 404)
        source = {**self.build.review["source"], "source_url": "https://other.example.invalid/"}
        self.build.review = {**self.build.review, "source": source}
        database.session.commit()
        self.assertEqual(self.admin.get(self.path).status_code, 409)

    def test_changed_original_image_bytes_cannot_be_served_as_verified_evidence(self):
        row = database.session.query(WebsiteOriginalView).filter_by(build_id=self.build.id, width=1440).one()
        row.screenshot = b"changed original screenshot"
        database.session.commit()
        self.assertEqual(self.admin.get(self.path + "/0/1440.jpg").status_code, 409)

    def test_current_original_positions_are_scoped_to_the_page_and_modified_catalogues_are_rejected(self):
        self.assertIsNone(self.admin.get(self.path + "/0").json["catalogue"])
        catalogue = prepare_original_catalogue(self.progress)
        detail = self.admin.get(self.path + "/0")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json["catalogue"]["items"], len(catalogue["items"]))
        self.assertTrue(detail.json["positions"])
        self.assertTrue(any(item["kind"] == "ARCHIVED_RESPONSE" for item in detail.json["catalogue"]["global_positions"]))
        self.assertTrue(all(origin["page"] == 0 for item in detail.json["positions"] for origin in item["origins"]))
        row = database.session.query(WebsiteOriginalCatalogue).one()
        row.catalogue = {**row.catalogue, "items": []}
        database.session.commit()
        self.assertEqual(self.admin.get(self.path + "/0").status_code, 409)

    @patch("app.rebuild_plan_refinement.assess_rebuild_proposal", side_effect=lambda context, images, previous_attempt: rebuild_proposal(context))
    @patch("app.rebuild_plan_refinement.assess_rebuild_review", return_value={**rebuild_review(), "uncertain": True})
    def test_page_plan_and_global_blockers_are_visible_only_with_current_original_evidence(self, reviewer, proposer):
        self.assertIsNone(self.admin.get(self.path + "/0").json["rebuild_plan"])
        prepare_original_catalogue(self.progress)
        workspace = AgentWorkspace(self.directory / "workspace", "own-source")
        with (
            patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=rebuild_proposal),
            patch(
                "app.rebuild_plan_execution.assess_rebuild_review",
                side_effect=lambda context, plan, images: {**rebuild_review(), "uncertain": context["page_index"] is None},
            ),
            self.assertRaises(SourceFunctionUnavailable),
        ):
            prepare_rebuild_plans(self.progress, workspace, [])
        self.assertEqual((proposer.call_count, reviewer.call_count), (1, 1))
        detail = self.admin.get(self.path + "/0")
        self.assertEqual(detail.status_code, 200)
        plan = detail.json["rebuild_plan"]
        self.assertEqual((plan["scope_status"], plan["overall_status"]), ("READY", "BLOCKED"))
        self.assertTrue(plan["blockers"])
        self.assertEqual(plan["record"]["page"]["plan"]["page_index"], 0)
        self.assertIsNone(plan["record"]["global"]["plan"]["page_index"])
        self.assertEqual(self.freelancer.get(self.path + "/0").status_code, 403)
        row = database.session.query(WebsiteRebuildPlan).filter_by(page_index=0).one()
        row.record = {**row.record, "status": "BLOCKED"}
        database.session.commit()
        self.assertEqual(self.admin.get(self.path + "/0").status_code, 409)

    def test_rejected_proposal_and_concrete_reason_remain_visible_and_cannot_be_replaced_afterward(self):
        prepare_original_catalogue(self.progress)
        workspace = AgentWorkspace(self.directory / "workspace", "own-source")

        def reject(context, images):
            raise InvalidRebuildAssessment(ValueError("Originalposition text-fixture (TEXT, OMIT) ist unzulässig"), context, {}, "PROPOSAL")

        with patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=reject), self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(self.progress, workspace, [])
        response = self.admin.get(self.path + "/0")
        self.assertEqual(response.status_code, 200)
        plan = response.json["rebuild_plan"]
        self.assertEqual((plan["scope_status"], plan["overall_status"]), ("BLOCKED", "BLOCKED"))
        self.assertIn("text-fixture", plan["blockers"][0]["reason"])
        state = self.build.review["rebuild_plan"]
        changed = {**state, "failed_attempts": {"0": {**state["failed_attempts"]["0"], "candidate_json": "changed"}}}
        self.build.review = {**self.build.review, "rebuild_plan": changed}
        database.session.commit()
        self.assertEqual(self.admin.get(self.path + "/0").status_code, 409)
