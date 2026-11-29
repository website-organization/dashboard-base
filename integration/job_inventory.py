from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.job_context import job_query
from app.models import CustomerOrder, Domain, Job, JobAttempt, JobLog, UpdateRequest, WebsiteBuild
from integration.inventory_fixtures import InventoryCase
from integration.payment_fixtures import confirmed_invoice


class ActualJobInventoryCases(InventoryCase):
    def test_admin_details_include_persistent_build_steps_and_counts_without_private_review_fields(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        build.review = {
            "token": "own-private-token-never-expose",
            "source": {"pages": [{"text": ["Original content"], "links": []}]},
            "build_steps": {"original_pages": {"status": "RUNNING", "started_at": "2026-11-19T10:00:00+00:00", "attempts": 1}},
        }
        database.session.commit()
        job = self.job("BUILD", {"build_id": build.id}, "RUNNING")
        result = self.get("/api/jobs/" + str(job.id))
        steps = {entry["id"]: entry for entry in result["build_progress"]["steps"]}
        self.assertEqual((steps["original_pages"]["status"], steps["original_pages"]["completed"]), ("RUNNING", 1))
        self.assertIsNone(steps["original_pages"]["total"])
        self.assertEqual(steps["original_verification"]["status"], "PENDING")
        self.assertTrue(result["build_progress"]["has_recorded_history"])
        self.assertNotIn("own-private-token-never-expose", str(result))
        self.assertEqual(self.freelancer_client.get("/api/jobs/" + str(job.id)).status_code, 403)

    def job(self, kind, payload, status="DONE"):
        value = Job(kind=kind, payload=payload, status=status, deduplication_key="own-job-inventory-" + str(database.session.query(Job).count()))
        database.session.add(value)
        database.session.commit()
        return value

    def test_actual_owner_joins_and_related_workflows_remain_scoped_to_exact_customer_and_build(self):
        customer, _, invoice = confirmed_invoice()
        other, _, foreign_invoice = confirmed_invoice(2)
        original = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        foreign = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == other.id))
        update = UpdateRequest(customer_id=customer.id, message_id="own-inventory-update", content="Own unchanged fixture")
        domain = Domain(customer_id=customer.id, hostname="own-job-inventory.example.invalid")
        database.session.add_all([update, domain])
        database.session.flush()
        changed = WebsiteBuild(customer_id=customer.id, update_request_id=update.id)
        database.session.add(changed)
        database.session.commit()
        order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == customer.id))
        plans = [
            ("BUILD", {"build_id": original.id}, "initial"),
            ("PREVIEW", {"build_id": original.id}, "initial"),
            ("UPDATE", {"update_request_id": update.id}, "update"),
            ("BUILD", {"build_id": changed.id}, "update"),
            ("PREVIEW", {"build_id": changed.id}, "update"),
            ("INVOICE", {"order_id": order.id}, "invoice"),
            ("MAIL", {"invoice_id": invoice.id, "template": "INVOICE"}, "invoice"),
            ("PAYMENT_MATCH", {"invoice_id": invoice.id}, "invoice"),
            ("MAIL", {"customer_id": customer.id, "template": "PREVIEW"}, "single"),
            ("PUBLISH", {"domain_id": domain.id}, "single"),
            ("WEBSITE_HEALTH", {"slug": customer.slug}, "single"),
            ("SYSTEM_MAIL", {"customer_id": customer.id}, "single"),
        ]
        created = [(self.job(kind, payload), group) for kind, payload, group in plans]
        foreign_jobs = [self.job("BUILD", {"build_id": foreign.id}), self.job("PAYMENT_MATCH", {"invoice_id": foreign_invoice.id})]
        unowned = [self.job("BANK_SYNC", {}), self.job("BUILD", {"build_id": "not-an-id"})]
        for job, group in created:
            with self.subTest(kind=job.kind, group=group, job_id=job.id):
                record = self.get("/api/jobs/" + str(job.id))
                self.assertEqual((record["job"]["customer_id"], record["job"]["slug"]), (customer.access_code, customer.slug))
                expected = {job.id} if group == "single" else {value.id for value, category in created if category == group}
                self.assertEqual({value["id"] for value in record["workflow"]}, expected)
        for job in foreign_jobs:
            with self.subTest(foreign_job=job.id):
                self.assertEqual(self.get("/api/jobs/" + str(job.id))["job"]["customer_id"], other.access_code)
        for job in unowned:
            with self.subTest(unowned_job=job.id):
                record = self.get("/api/jobs/" + str(job.id))
                self.assertIsNone(record["job"]["customer_id"])
                self.assertEqual([row["id"] for row in record["workflow"]], [job.id])
        listing = self.get("/api/jobs", view="HISTORY", include_system="true", page_size=50)
        self.assertEqual((listing["total"], len(listing["items"]), len({row["id"] for row in listing["items"]})), (13, 13, 13))
        self.assertEqual(self.client.get("/api/jobs/" + str(created[0][0].id)).status_code, 401)
        self.assertEqual(self.freelancer_client.get("/api/jobs/" + str(created[0][0].id)).status_code, 403)
        self.assertEqual(database.session.query(Job).count(), 16)
        self.assertTrue(all(row.status == "DONE" for row in database.session.scalars(select(Job))))

    def test_conflicting_health_payload_owner_never_duplicates_or_breaks_existing_job_report(self):
        customer = self.customer(1, ordered=False)
        other = self.customer(2, ordered=False)
        job = self.job("WEBSITE_HEALTH", {"slug": customer.slug, "customer_id": other.id}, "FAILED")
        rows = database.session.execute(job_query().where(Job.id == job.id)).all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][1].id, customer.id)
        listing = self.get("/api/jobs", view="FAILED", include_system="true")
        self.assertEqual((listing["total"], [row["id"] for row in listing["items"]]), (1, [job.id]))
        details = self.get("/api/jobs/" + str(job.id))
        self.assertEqual(details["job"]["customer_id"], customer.access_code)
        self.assertEqual([row["id"] for row in details["workflow"]], [job.id])
        self.assertEqual(
            (database.session.get(Job, job.id).status, database.session.get(Job, job.id).payload),
            ("FAILED", {"slug": customer.slug, "customer_id": other.id}),
        )

    def test_build_corrections_remain_one_order_until_preview_completion_and_retry_uses_failed_step(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        root = self.job("BUILD", {"build_id": build.id})
        preview = self.job("PREVIEW", {"build_id": build.id}, "PENDING")
        repair = self.job("BUILD", {"build_id": build.id}, "RUNNING")
        for job in [root, repair]:
            database.session.add(JobAttempt(job_id=job.id, number=1, started_at=datetime.now(UTC), result=job.status))
            database.session.add(JobLog(job_id=job.id, event="OWN_WORKFLOW_PROOF"))
        database.session.commit()
        listing = self.get("/api/jobs", view="RUNNING", search="Website erstellen")
        self.assertEqual((listing["total"], listing["items"][0]["id"], listing["counts"]["HISTORY"]), (1, root.id, 0))
        details = self.get("/api/jobs/" + str(root.id))
        self.assertEqual((details["job"]["kind"], details["job"]["status"]), ("BUILD", "RUNNING"))
        self.assertEqual(len(details["attempts"]), 2)
        self.assertEqual({row["id"] for row in details["workflow"]}, {root.id, preview.id, repair.id})
        self.assertTrue(all(f"#{job.id}" in str(details["logs"]) for job in [root, repair]))
        repair.status = "FAILED"
        database.session.commit()
        retry = self.admin_client.post(f"/api/jobs/{root.id}/retry", json={}, headers=self.headers)
        self.assertEqual(retry.status_code, 200, retry.json)
        self.assertEqual((root.status, repair.status), ("DONE", "PENDING"))
        repair.status, preview.status = "DONE", "FAILED"
        database.session.commit()
        failed = self.get("/api/jobs", view="FAILED")
        self.assertEqual([row["id"] for row in failed["items"]], [root.id])
        response = self.admin_client.post(f"/api/jobs/{root.id}/retry", json={}, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((response.json["id"], response.json["status"]), (root.id, "PENDING"))
        self.assertEqual((root.status, preview.status), ("DONE", "PENDING"))
        waiting = self.get("/api/jobs", view="WAITING", search=str(root.id))
        self.assertEqual((waiting["total"], waiting["counts"]["HISTORY"]), (1, 0))
        preview.status = "DONE"
        database.session.commit()
        history = self.get("/api/jobs", view="HISTORY")
        self.assertEqual((history["total"], history["items"][0]["id"], history["items"][0]["status"]), (1, root.id, "DONE"))
        root.status = "FAILED"
        database.session.commit()
        self.assertEqual(self.get("/api/jobs", view="FAILED")["total"], 0)
        self.assertEqual(database.session.query(Job).count(), 3)
