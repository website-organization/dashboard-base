from sqlalchemy import select

from app.database import database
from app.job_context import job_query
from app.models import CustomerOrder, Domain, Job, UpdateRequest, WebsiteBuild
from integration.inventory_fixtures import InventoryCase
from integration.payment_fixtures import confirmed_invoice


class ActualJobInventoryCases(InventoryCase):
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
        self.assertEqual((listing["total"], len(listing["items"]), len({row["id"] for row in listing["items"]})), (16, 16, 16))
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
