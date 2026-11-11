from copy import deepcopy
from datetime import UTC, datetime

from app.database import database
from app.demo_retirement import retirement_authorized
from app.job_action_required import JobActionRequired
from app.models import AuditLog, Job, JobAttempt, UpdateRequest, WebsiteBuild
from app.queue import finish
from integration.preview_fixtures import ready_preview
from integration.retirement_fixtures import claimed_cleanup, cleanup_request
from integration.support import IntegrationCase


class ActualRetirementRequestCases(IntegrationCase):
    def test_manual_request_is_version_bound_and_idempotent(self):
        preview, job, body = cleanup_request(self)
        operation, identifier = job.payload["operation"], job.id
        response = preview.admin_client.post(
            "/api/websites/" + preview.customer.slug + "/preview/delete", json=body, headers={"X-CSRF-Token": preview.admin_csrf}
        )
        self.assertEqual((response.status_code, response.json["id"]), (202, identifier))
        self.assertEqual(
            (response.json["kind"], response.json["slug"], response.json["customer_id"]),
            ("DEMO_CLEANUP", preview.customer.slug, preview.customer.access_code),
        )
        self.assertEqual(database.session.get(Job, identifier).payload["operation"], operation)
        self.assertEqual(database.session.query(Job).filter_by(kind="DEMO_CLEANUP").count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="DELETE_PREVIEW_REQUESTED").count(), 1)

    def test_portal_and_freelancer_cannot_request_preview_deletion(self):
        preview = ready_preview(self)
        path = "/api/websites/" + preview.customer.slug + "/preview/delete"
        body = {"commit": preview.publication["commit"], "sequence": 1, "confirmed": True}
        self.assertEqual(self.client.post(path, json=body).status_code, 401)
        freelancer = self.application.test_client()
        login = freelancer.post("/api/login", json={"username": "own-integration-freelancer", "password": "Own-Freelancer-Password!"})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(freelancer.post(path, json=body, headers={"X-CSRF-Token": login.json["csrf_token"]}).status_code, 403)
        self.assertEqual(database.session.query(Job).filter_by(kind="DEMO_CLEANUP").count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL").one().status, "PENDING")

    def test_failed_cleanup_can_restart_without_reusing_old_operation(self):
        selected = claimed_cleanup(self)
        old_operation = selected.payload["operation"]
        finish(selected.envelope, JobActionRequired("Own stopped cleanup"))
        preview = selected.preview
        response = preview.admin_client.post(
            "/api/websites/" + preview.customer.slug + "/preview/delete", json=selected.body, headers={"X-CSRF-Token": preview.admin_csrf}
        )
        self.assertEqual((response.status_code, response.json["id"]), (202, selected.job_id))
        job = database.session.get(Job, selected.job_id)
        self.assertEqual((job.status, job.attempts), ("PENDING", 0))
        self.assertNotEqual(job.payload["operation"], old_operation)
        self.assertEqual(job.payload["state"], {"requested_by": preview.admin.id})
        self.assertFalse(retirement_authorized(old_operation))
        self.assertEqual(database.session.query(JobAttempt).filter_by(job_id=job.id).one().result, "FAILED")

    def test_invalid_or_stale_version_cannot_cancel_work_or_enqueue_cleanup(self):
        preview = ready_preview(self)
        body = {"commit": preview.publication["commit"], "sequence": 1, "confirmed": True}
        for changes, status in [
            ({"confirmed": False}, 400),
            ({"confirmed": 1}, 400),
            ({"sequence": True}, 400),
            ({"sequence": 2}, 409),
            ({"commit": "not a commit"}, 400),
            ({"extra": True}, 400),
        ]:
            with self.subTest(changes=changes):
                response = preview.admin_client.post(
                    "/api/websites/" + preview.customer.slug + "/preview/delete",
                    json={**deepcopy(body), **changes},
                    headers={"X-CSRF-Token": preview.admin_csrf},
                )
                self.assertEqual(response.status_code, status)
                self.assertEqual(database.session.query(Job).filter_by(kind="DEMO_CLEANUP").count(), 0)
                self.assertEqual(database.session.query(Job).filter_by(kind="MAIL").one().status, "PENDING")

    def test_deletion_cancels_own_update_work_but_preserves_published_build(self):
        preview = ready_preview(self)
        update = UpdateRequest(customer_id=preview.customer.id, message_id="own-retirement-update", content="Own change")
        database.session.add(update)
        database.session.flush()
        build = WebsiteBuild(customer_id=preview.customer.id, update_request_id=update.id, status="BUILDING")
        work = Job(kind="UPDATE", deduplication_key="own-update-work", payload={"update_request_id": update.id})
        database.session.add_all([build, work])
        database.session.commit()
        response = preview.admin_client.post(
            "/api/websites/" + preview.customer.slug + "/preview/delete",
            json={"commit": preview.publication["commit"], "sequence": 1, "confirmed": True},
            headers={"X-CSRF-Token": preview.admin_csrf},
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual((work.status, update.status, build.status), ("CANCELLED", "FAILED", "FAILED"))
        self.assertEqual(build.review["cancelled"], "PREVIEW_REMOVED")
        self.assertEqual(database.session.get(WebsiteBuild, preview.build.id).status, "PUSHED")
        self.assertEqual(database.session.query(Job).filter_by(kind="MAIL").one().status, "CANCELLED")

    def test_authorization_requires_dispatch_current_version_actor_and_active_job(self):
        selected = claimed_cleanup(self)
        job = database.session.get(Job, selected.job_id)
        operation = job.payload["operation"]
        self.assertFalse(retirement_authorized(operation))
        job.payload = {**job.payload, "state": {**job.payload["state"], "dispatch_started_at": datetime.now(UTC).isoformat()}}
        database.session.commit()
        self.assertEqual(self.client.get("/api/demo-retirements/" + operation + "/authorize").status_code, 204)
        self.assertEqual(self.client.get("/api/demo-retirements/" + "0" * 32 + "/authorize").status_code, 403)
        selected.preview.admin.role = "FREELANCER"
        database.session.commit()
        self.assertFalse(retirement_authorized(operation))
        selected.preview.admin.role = "ADMIN"
        job.payload = {**job.payload, "publication": {**job.payload["publication"], "sequence": 2}}
        database.session.commit()
        self.assertFalse(retirement_authorized(operation))
        job.status = "DONE"
        database.session.commit()
        self.assertFalse(retirement_authorized(operation))
