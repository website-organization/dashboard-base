import hashlib
import json

from sqlalchemy import select

from app.database import database
from app.interactive_content import interactive_content_checks
from app.interactive_state import save_interactive_control
from app.job_deferred import JobDeferred
from app.mock_browser import run_browser_step
from app.models import Customer, MockBrowserTask, PortalRequest, PortalUpload, UpdateRequest, WebsiteBuild
from integration.fixtures import approved_customer
from integration.interactive_fixtures import InteractiveCase


class InteractiveContentCases(InteractiveCase):
    def setUp(self):
        super().setUp()
        self.run = self.start_interactive()
        self.advance_interactive(self.run)
        self.advance_interactive(self.run)
        self.assertEqual(self.action(self.run, "continue").status_code, 200)
        self.advance_interactive(self.run)
        self.case = self.interactive_case(self.run)
        self.customer = database.session.get(Customer, self.case.customer_id)
        save_interactive_control(self.run, mode="AUTOMATIC")
        database.session.commit()

    def request(self, ordinal, admin=False):
        marker = f"Mock-Update 03 {self.run.id[:6]} {ordinal}"
        prompt = f"Interaktive Adminänderung {ordinal} {self.run.id[:6]}." if admin else f"„{marker}“ „{marker} Grafik“ „Own test job“"
        update = UpdateRequest(customer_id=self.customer.id, message_id=f"own-content-{ordinal}-{admin}", content=prompt)
        database.session.add(update)
        database.session.flush()
        request = PortalRequest(
            customer_id=self.customer.id, update_request_id=update.id, request_key=str(update.id), prompt=prompt, content_sha256="a" * 64
        )
        build = WebsiteBuild(customer_id=self.customer.id, update_request_id=update.id, status="PUSHED")
        database.session.add_all([request, build])
        database.session.flush()
        if not admin:
            content = f"own-image-{ordinal}".encode()
            database.session.add(
                PortalUpload(
                    request_id=request.id,
                    filename=f"own-{ordinal}.png",
                    content_type="image/png",
                    content=content,
                    sha256=hashlib.sha256(content).hexdigest(),
                )
            )
        database.session.commit()
        return build

    def test_selected_version_requires_all_earlier_own_prompts_images_and_admin_changes(self):
        self.request(1, admin=True)
        first = self.request(1)
        second = self.request(2)
        self.request(3)
        checks = interactive_content_checks(self.case, self.run, f"{second.id}:" + "a" * 40 + ":1", "review")
        self.assertIn(f"Mock-Update 03 {self.run.id[:6]} 1", checks["texts"])
        self.assertIn(f"Mock-Update 03 {self.run.id[:6]} 2", checks["texts"])
        self.assertNotIn(f"Mock-Update 03 {self.run.id[:6]} 3", checks["texts"])
        self.assertIn(f"Interaktive Adminänderung 1 {self.run.id[:6]}.", checks["texts"])
        self.assertEqual(len(checks["images"]), 2)
        earlier = interactive_content_checks(self.case, self.run, f"{first.id}:" + "a" * 40 + ":1", "live")
        self.assertEqual(len(earlier["images"]), 1)

    def test_manual_requests_and_business_actions_do_not_acquire_automatic_content_requirements(self):
        build = self.request(1)
        version = f"{build.id}:" + "a" * 40 + ":1"
        self.assertIsNone(interactive_content_checks(self.case, self.run, version, "update"))
        save_interactive_control(self.run, mode="INTERACTIVE")
        self.assertIsNone(interactive_content_checks(self.case, self.run, version, "review"))

    def test_modified_uploaded_bytes_cannot_become_the_expected_browser_checksum(self):
        build = self.request(1)
        database.session.scalars(select(PortalUpload)).one().content = b"changed"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "verändert"):
            interactive_content_checks(self.case, self.run, f"{build.id}:" + "a" * 40 + ":1", "review")

    def test_actual_version_bound_browser_request_contains_all_expected_content(self):
        first = self.request(1)
        second = self.request(2)
        version = f"{second.id}:" + "a" * 40 + ":1"
        with self.assertRaises(JobDeferred):
            run_browser_step(self.case.id, "review", version)
        task = database.session.scalars(select(MockBrowserTask)).one()
        content = json.loads((self.directory / "requests" / (task.id + ".json")).read_text())
        self.assertEqual(content["version"], version)
        self.assertEqual(content["contentChecks"], interactive_content_checks(self.case, self.run, version, "review"))
        self.assertEqual(len(content["contentChecks"]["images"]), 2)
        self.assertLess(first.id, second.id)

    def test_foreign_customer_prompts_with_matching_marker_are_never_included(self):
        self.customer = approved_customer(456)
        build = self.request(1)
        self.assertIsNone(interactive_content_checks(self.case, self.run, f"{build.id}:" + "a" * 40 + ":1", "review"))
