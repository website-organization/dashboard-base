from sqlalchemy import select

from app.database import database
from app.interactive_portal import inspect_interactive_live
from app.interactive_review import inspect_interactive_build
from app.job_deferred import JobDeferred
from app.models import AuditLog, Customer, Domain, Job, PortalRequest, UpdateRequest, WebsiteBuild
from integration.interactive_fixtures import InteractiveCase


class InteractiveBusinessFailureCases(InteractiveCase):
    def setUp(self):
        super().setUp()
        self.run = self.start_interactive()
        self.advance_interactive(self.run)
        self.advance_interactive(self.run)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        self.advance_interactive(self.run)
        self.case = self.interactive_case(self.run)
        self.customer = database.session.get(Customer, self.case.customer_id)
        self.build = database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == self.customer.id)).one()

    def failed_job(self, kind, payload):
        job = Job(kind=kind, payload=payload, deduplication_key="own-failed-" + kind, status="FAILED")
        database.session.add(job)
        database.session.commit()

    def admin_update(self):
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-admin-failure", content="Own admin revision")
        database.session.add(update)
        database.session.flush()
        request = PortalRequest(
            customer_id=self.customer.id, update_request_id=update.id, request_key="b" * 32, prompt=update.content, content_sha256="a" * 64
        )
        database.session.add(request)
        database.session.flush()
        database.session.add(AuditLog(actor_id=self.admin.id, action="REQUEST_ADMIN_DEMO_CHANGE", entity=str(request.id)))
        database.session.commit()
        return update

    def test_exhausted_initial_build_job_ends_waiting_even_when_build_stays_source_ready(self):
        job = database.session.scalar(select(Job).where(Job.payload == {"build_id": self.build.id}, Job.kind == "BUILD"))
        job.status, self.build.status = "FAILED", "SOURCE_READY"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            inspect_interactive_build(self.case)

    def test_failed_admin_update_before_new_build_is_not_mistaken_for_previous_ready_demo(self):
        self.build.status = "PUSHED"
        update = self.admin_update()
        self.failed_job("UPDATE", {"update_request_id": update.id})
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            inspect_interactive_build(self.case)

    def test_failed_admin_update_with_existing_source_ready_build_is_reported(self):
        update = self.admin_update()
        self.build.update_request_id, self.build.status = update.id, "SOURCE_READY"
        self.failed_job("UPDATE", {"update_request_id": update.id})
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            inspect_interactive_build(self.case)

    def test_exhausted_own_live_publish_job_ends_waiting(self):
        domain = Domain(customer_id=self.customer.id, hostname="live-target-mock-site-03.bievjucs-websites.de", publish_generation=3)
        database.session.add(domain)
        database.session.flush()
        self.case.report = {**self.case.report, "initial": {"build_id": self.build.id, "publication": {"commit": "a" * 40}}}
        self.failed_job("PUBLISH", {"domain_id": domain.id, "generation": 3})
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            inspect_interactive_live(self.case)

    def test_foreign_failed_job_does_not_fail_own_running_build(self):
        self.failed_job("BUILD", {"build_id": self.build.id + 1000})
        with self.assertRaises(JobDeferred):
            inspect_interactive_build(self.case)

    def test_completed_build_waits_for_actual_preview_storage_to_be_published(self):
        self.build.status = "PUSHED"
        database.session.commit()
        with self.assertRaises(JobDeferred):
            inspect_interactive_build(self.case)

    def test_failed_preview_job_ends_waiting_when_preview_storage_is_not_yet_available(self):
        self.build.status = "PUSHED"
        self.failed_job("PREVIEW", {"build_id": self.build.id})
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            inspect_interactive_build(self.case)
