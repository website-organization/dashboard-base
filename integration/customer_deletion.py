from sqlalchemy import delete, select

from app.database import database
from app.models import Customer, Job, Target, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class CustomerDeletionCases(InventoryCase):
    def test_unstarted_customer_is_deleted_and_lead_is_retained(self):
        customer = self.customer(710, ordered=False)
        database.session.execute(delete(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        database.session.commit()
        identifier, target_id = customer.id, customer.target_id
        path = "/api/admin/customers/" + customer.access_code
        self.assertEqual(self.client.delete(path).status_code, 401)
        self.assertEqual(self.freelancer_client.delete(path, headers=self.freelancer_headers).status_code, 403)
        self.assertEqual(self.admin_client.delete(path, headers=self.headers).status_code, 204)
        database.session.expire_all()
        self.assertIsNone(database.session.get(Customer, identifier))
        self.assertIsNotNone(database.session.get(Target, target_id))
        self.assertEqual(self.admin_client.delete(path, headers=self.headers).status_code, 404)

    def test_cancelled_generation_is_removed_with_customer(self):
        customer = self.customer(711, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        build.status, build.commit_sha, build.review = "PENDING", None, {}
        job = Job(kind="BUILD", deduplication_key="initial-build:" + customer.id, payload={"build_id": build.id}, status="CANCELLED")
        database.session.add(job)
        database.session.commit()
        identifier, build_id, job_id = customer.id, build.id, job.id
        result = self.admin_client.delete("/api/admin/customers/" + customer.access_code, headers=self.headers)
        self.assertEqual(result.status_code, 204, result.json)
        database.session.expire_all()
        self.assertIsNone(database.session.get(Customer, identifier))
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(Job, job_id))

    def test_running_generation_and_ordered_customer_are_retained(self):
        customer = self.customer(712)
        path = "/api/admin/customers/" + customer.access_code
        self.assertEqual(self.admin_client.delete(path, headers=self.headers).status_code, 409)
        other = self.customer(713, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == other.id))
        build.status, build.commit_sha, build.review = "PENDING", None, {}
        database.session.add(Job(kind="BUILD", deduplication_key="initial-build:" + other.id, payload={"build_id": build.id}, status="RUNNING"))
        database.session.commit()
        result = self.admin_client.delete("/api/admin/customers/" + other.access_code, headers=self.headers)
        self.assertEqual(result.status_code, 409, result.json)
        self.assertIsNotNone(database.session.get(Customer, other.id))
