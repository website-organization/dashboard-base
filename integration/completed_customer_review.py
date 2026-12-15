from types import SimpleNamespace

from sqlalchemy import literal, select

from app.customer_stages import customer_stage
from app.database import database
from app.models import Customer, CustomerOrder, Domain, Invoice, Job, WebsiteBuild
from app.preview_requirements import required_build_checks
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class CompletedCustomerReviewCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.customer.preview_status = "REVIEW_PENDING"
        self.build = database.session.scalar(select(WebsiteBuild))
        database.session.commit()

    def stage(self, status, *, check="PASSED", verified=True):
        self.build.review_summary = {
            "independent_website": True,
            "checks": {"selective_build": check},
            "source_functions_verified": verified,
            "source_function_policy": 1,
            "source_functions": {"status": None},
            "job_view": {"pipeline": {"status": status}},
        }
        database.session.commit()
        query = (
            select(customer_stage(literal(False)))
            .select_from(Customer)
            .join(WebsiteBuild, WebsiteBuild.customer_id == Customer.id)
            .outerjoin(CustomerOrder, CustomerOrder.customer_id == Customer.id)
            .outerjoin(Invoice, Invoice.customer_id == Customer.id)
            .outerjoin(Domain, Domain.customer_id == Customer.id)
        )
        return database.session.scalar(query)

    def test_completed_and_passed_workflows_are_ready_without_removed_inspection_check(self):
        for status in ("PASSED", "COMPLETED"):
            with self.subTest(status=status):
                self.assertEqual(self.stage(status), "DEMO_REVIEW")
                build = SimpleNamespace(review={"independent_website": True, "pipeline": {"status": status}})
                self.assertEqual(required_build_checks(build), {"selective_build"})

    def test_failed_or_running_workflows_and_missing_build_proofs_stay_unready(self):
        for status, check, verified in (
            ("RUNNING", "PASSED", True),
            ("FAILED", "PASSED", True),
            ("PASSED", "FAILED", True),
            ("PASSED", "PASSED", False),
        ):
            with self.subTest(status=status, check=check, verified=verified):
                self.assertEqual(self.stage(status, check=check, verified=verified), "DEMO_PREPARING")
        build = SimpleNamespace(review={"independent_website": True, "pipeline": {"status": "RUNNING"}})
        self.assertIn("iteration_inspection", required_build_checks(build))

    def test_active_build_stays_in_preparation_even_with_a_previous_passed_workflow(self):
        database.session.add(Job(kind="BUILD", status="PENDING", deduplication_key="own-completed-review", payload={"build_id": self.build.id}))
        database.session.commit()
        self.assertEqual(self.stage("PASSED"), "DEMO_PREPARING")
