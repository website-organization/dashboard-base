from unittest.mock import patch

from sqlalchemy import select

from app.build_artifact_records import artifact_records
from app.build_progress import BuildAlreadyRunning
from app.database import database
from app.models import Job, Target, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class CustomerDemoRestartCases(InventoryCase):
    def cancelled(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        job = Job(
            kind="BUILD",
            payload={"build_id": build.id},
            deduplication_key="initial-build:" + customer.id,
            status="CANCELLED",
            last_error="MANUAL_CANCEL",
            data_cleaned=False,
        )
        database.session.add(job)
        database.session.commit()
        return customer, build, job

    def start(self, customer):
        return self.admin_client.post(f"/api/admin/customers/{customer.access_code}/demo", json={}, headers=self.headers)

    def test_cancelled_customer_can_start_a_fresh_demo_while_old_order_remains_in_history(self):
        customer, old, job = self.cancelled()
        result = self.get("/api/admin/customers", category="DEMO_NOT_STARTED")
        self.assertEqual((result["total"], result["counts"]["DEMO_NOT_STARTED"]), (1, 1))
        self.assertIn(f"/api/admin/reviews/{customer.access_code}/open", result["items"][0]["customer_url"])
        response = self.start(customer)
        self.assertEqual(response.status_code, 202, response.json)
        database.session.expire_all()
        fresh = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id).order_by(WebsiteBuild.id.desc()))
        self.assertNotEqual(fresh.id, old.id)
        queued = database.session.scalar(select(Job).where(Job.deduplication_key == "initial-build:" + customer.id))
        self.assertNotEqual(queued.id, job.id)
        self.assertEqual((queued.status, queued.payload), ("PENDING", {"build_id": fresh.id}))
        self.assertEqual(job.status, "CANCELLED")
        self.assertTrue(job.data_cleaned)
        self.assertEqual(self.get("/api/jobs", view="HISTORY")["items"][0]["id"], job.id)
        self.assertEqual(self.get("/api/admin/customers", category="DEMO_PREPARING")["total"], 1)
        self.assertEqual(self.get("/api/admin/customers", category="DEMO_NOT_STARTED")["total"], 0)
        self.assertEqual(self.start(customer).status_code, 409)
        self.assertEqual(database.session.query(WebsiteBuild).count(), 2)
        fresh.review = {"stage": "PENDING", "token": "own-new-private-token"}
        database.session.commit()
        self.assertEqual(self.get(f"/api/jobs/{job.id}", compact="true")["job"]["status"], "CANCELLED")
        self.assertEqual(artifact_records("resources", old.id), [])
        self.assertEqual(fresh.review["token"], "own-new-private-token")

    def test_restart_waits_for_the_cancelled_writer_and_respects_cleanup_failure(self):
        customer, _, job = self.cancelled()
        for error in [BuildAlreadyRunning(), ValueError("own foreign manifest")]:
            with patch("app.demo_restart.cleanup_build", side_effect=error):
                self.assertEqual(self.start(customer).status_code, 409)
            self.assertEqual(database.session.query(WebsiteBuild).count(), 1)
            self.assertEqual(job.deduplication_key, "initial-build:" + customer.id)

    def test_restart_is_admin_only_requires_csrf_and_valid_consent(self):
        customer, _, _ = self.cancelled()
        path = f"/api/admin/customers/{customer.access_code}/demo"
        self.assertEqual(self.client.post(path, json={}).status_code, 401)
        self.assertEqual(self.freelancer_client.post(path, json={}, headers=self.freelancer_headers).status_code, 403)
        self.assertEqual(self.admin_client.post(path, json={}).status_code, 403)
        target = database.session.get(Target, customer.target_id)
        target.email_approved = False
        database.session.commit()
        self.assertEqual(self.start(customer).status_code, 409)
        self.assertEqual(database.session.query(WebsiteBuild).count(), 1)

    def test_paused_demo_stays_in_preparation_and_cancelled_pushed_demo_can_restart(self):
        customer, build, job = self.cancelled()
        job.status, job.paused = "PENDING", True
        database.session.commit()
        self.assertEqual(self.get("/api/admin/customers", category="DEMO_NOT_STARTED")["total"], 0)
        self.assertEqual(self.get("/api/admin/customers", category="DEMO_PREPARING")["total"], 1)
        self.assertEqual(self.start(customer).status_code, 409)
        job.status, job.paused, build.status = "CANCELLED", False, "PUSHED"
        database.session.commit()
        self.assertEqual(self.start(customer).status_code, 202)
