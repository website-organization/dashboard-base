from sqlalchemy import select

from app.database import database
from app.interactive_builds import completed_admin_changes, interactive_build
from app.interactive_definition import interactive_control
from app.job_deferred import JobDeferred
from app.models import AuditLog, Customer, Job, PortalRequest, UpdateRequest, WebsiteBuild
from integration.interactive_fixtures import InteractiveCase


class InteractiveBuildCorrelationCases(InteractiveCase):
    def setUp(self):
        super().setUp()
        self.run = self.start_interactive()
        self.advance_interactive(self.run)
        self.advance_interactive(self.run)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        self.advance_interactive(self.run)
        self.case = self.interactive_case(self.run)
        self.customer = database.session.get(Customer, self.case.customer_id)
        self.previous = database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == self.customer.id)).one()
        self.previous.status = "PUSHED"
        database.session.commit()

    def update(self, admin=False):
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-update-" + str(len(database.session.new)), content="Own actual prompt")
        database.session.add(update)
        database.session.flush()
        update.message_id = "own-update-" + str(update.id)
        record = PortalRequest(
            customer_id=self.customer.id, update_request_id=update.id, request_key=str(update.id), prompt=update.content, content_sha256="a" * 64
        )
        database.session.add(record)
        database.session.flush()
        if admin:
            database.session.add(AuditLog(actor_id=self.admin.id, action="REQUEST_ADMIN_DEMO_CHANGE", entity=str(record.id)))
        database.session.commit()
        return update

    def expect_waiting(self, update):
        self.case.report = {**self.case.report, "update_request_id": update.id}
        database.session.commit()
        with self.assertRaises(JobDeferred):
            interactive_build(self.case, self.customer, True)
        self.assertEqual(interactive_control(self.run.report)["updates"], 0)
        self.assertEqual(self.case.stage, "INITIAL_BUILD")

    def test_pending_own_prompt_waits_for_its_build_instead_of_reusing_previous_publication(self):
        update = self.update()
        self.expect_waiting(update)

    def test_old_completed_admin_change_cannot_count_as_new_pending_prompt(self):
        previous = self.update(admin=True)
        self.previous.update_request_id = previous.id
        database.session.commit()
        self.assertEqual(completed_admin_changes(self.case), [self.previous.id])
        self.expect_waiting(self.update())

    def test_unchanged_own_prompt_or_admin_revision_cannot_increase_change_counters(self):
        update = self.update(admin=True)
        build = WebsiteBuild(customer_id=self.customer.id, update_request_id=update.id, status="UNCHANGED")
        database.session.add(build)
        self.case.report = {**self.case.report, "update_request_id": update.id}
        database.session.commit()
        for action in [lambda: interactive_build(self.case, self.customer, True), lambda: completed_admin_changes(self.case)]:
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(interactive_control(self.run.report)["updates"], 0)
        self.assertEqual(interactive_control(self.run.report)["admin_changes"], 0)

    def test_completed_own_prompt_uses_only_its_actual_build_and_later_completed_admin_revision(self):
        update = self.update()
        own = WebsiteBuild(customer_id=self.customer.id, update_request_id=update.id, status="PUSHED")
        database.session.add(own)
        self.case.report = {**self.case.report, "update_request_id": update.id}
        database.session.commit()
        self.assertEqual(interactive_build(self.case, self.customer, True).id, own.id)
        revision = self.update(admin=True)
        revised = WebsiteBuild(customer_id=self.customer.id, update_request_id=revision.id, status="PUSHED")
        database.session.add(revised)
        database.session.commit()
        self.assertEqual(interactive_build(self.case, self.customer, True).id, revised.id)

    def test_failed_own_job_is_reported_instead_of_waiting_forever_on_an_old_build(self):
        update = self.update()
        database.session.add(Job(kind="UPDATE", deduplication_key="own-failed-update", payload={"update_request_id": update.id}, status="FAILED"))
        self.case.report = {**self.case.report, "update_request_id": update.id}
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "fehlgeschlagen"):
            interactive_build(self.case, self.customer, True)
