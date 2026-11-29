from app.database import database
from app.models import Customer, Job, Target, WebsiteBuild
from integration.inventory_fixtures import InventoryCase


class ActualCustomerInventoryCases(InventoryCase):
    def test_actual_customer_inventory_requires_admin_and_current_contact_consent(self):
        customer = self.customer(1)
        for endpoint in ["/api/admin/customers", "/api/admin/customers/" + customer.access_code, "/api/websites"]:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.client.get(endpoint).status_code, 401)
                self.assertEqual(self.freelancer_client.get(endpoint).status_code, 403)
                self.assertEqual(self.admin_client.get(endpoint).status_code, 200)
        target = database.session.get(Target, customer.target_id)
        for field, value in [("email_approved", False), ("consent_at", None), ("telephone_status", "NOT_REACHED")]:
            original = getattr(target, field)
            setattr(target, field, value)
            database.session.commit()
            with self.subTest(revoked=field):
                self.assertEqual(self.get("/api/admin/customers")["total"], 0)
                self.assertEqual(self.admin_client.get("/api/admin/customers/" + customer.access_code).status_code, 404)
                self.assertEqual(self.get("/api/websites")["total"], 0)
            setattr(target, field, original)
            database.session.commit()

    def test_actual_customer_filters_pagination_counts_and_literal_search_are_consistent(self):
        for index in range(1, 23):
            self.customer(index)
        target = database.session.get(Target, database.session.get(Customer, "own00003").target_id)
        target.contact_person = "Own literal %_ mark"
        database.session.commit()
        first = self.get("/api/admin/customers", page=1, page_size=10)
        second = self.get("/api/admin/customers", page=2, page_size=10)
        third = self.get("/api/admin/customers", page=3, page_size=10)
        self.assertEqual((first["total"], len(first["items"]), len(third["items"])), (22, 10, 2))
        self.assertEqual(first["counts"]["INVOICE_REQUESTED"], 22)
        self.assertEqual(len({row["customer_id"] for value in [first, second, third] for row in value["items"]}), 22)
        literal = self.get("/api/admin/customers", search="%_")
        self.assertEqual((literal["total"], literal["items"][0]["customer_id"]), (1, "OwnCode003"))
        self.assertEqual(self.get("/api/admin/customers", category="LIVE")["total"], 0)
        self.assertEqual(self.get("/api/admin/customers", category="LIVE")["counts"]["INVOICE_REQUESTED"], 22)
        self.assertEqual(self.get("/api/admin/customers", page=2147483647)["items"], [])

    def test_actual_customer_inventory_rejects_invalid_filters_and_exact_page_boundaries(self):
        self.customer(1)
        for values in [{"category": "unknown"}, {"search": "x" * 201}, {"page": 0}, {"page": 2147483648}, {"page": "x"}, {"page_size": 30}]:
            with self.subTest(query=values):
                self.assertEqual(self.admin_client.get("/api/admin/customers", query_string=values).status_code, 400)
        for size in [10, 20, 50]:
            self.assertEqual(self.get("/api/admin/customers", page_size=size)["total"], 1)
        self.assertEqual(self.get("/api/admin/customers", search="x" * 200)["total"], 0)

    def test_actual_customer_inventory_distinguishes_preparation_work_from_missing_preview(self):
        customer = self.customer(1, ordered=False)
        self.assertEqual(self.get("/api/admin/customers")["total"], 0)
        database.session.query(WebsiteBuild).one().status = "PENDING"
        job = Job(
            kind="BUILD",
            deduplication_key="own-inventory-build",
            status="PENDING",
            payload={"build_id": database.session.query(WebsiteBuild).one().id},
        )
        database.session.add(job)
        database.session.commit()
        result = self.get("/api/admin/customers")
        self.assertEqual((result["total"], result["items"][0]["category"]), (1, "DEMO_PREPARING"))
        self.assertEqual(result["items"][0]["work"], [job.id])
        self.assertEqual(result["items"][0]["customer_id"], customer.access_code)
        job.status = "CANCELLED"
        database.session.commit()
        self.assertEqual(self.get("/api/admin/customers")["items"][0]["category"], "DEMO_NOT_STARTED")
