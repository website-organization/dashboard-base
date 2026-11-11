from concurrent.futures import ThreadPoolExecutor

from flask import session
from sqlalchemy import event

from app.admin_preview_settings import generate_preview_password
from app.database import database
from app.demo_access import preview_serializer
from app.portal_review_access import login_reviewer
from app.preview_address import preview_hostname
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualReviewerRotationRaceCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.preview = ready_preview(self)
        self.actor_id = self.preview.admin.id
        result = generate_preview_password({"confirmed": True, "version": 0}, self.actor_id)
        self.password = result["password"]

    def rotate_after_authentication_commit(self):
        target = database.session()

        def rotate():
            with self.application.app_context():
                return generate_preview_password({"confirmed": True, "version": 1}, self.actor_id)

        def committed(transaction):
            with ThreadPoolExecutor(max_workers=1) as executor:
                self.assertEqual(executor.submit(rotate).result(timeout=10)["version"], 2)

        event.listen(target, "after_commit", committed, once=True)
        self.addCleanup(lambda: event.remove(target, "after_commit", committed) if event.contains(target, "after_commit", committed) else None)

    def test_actual_rotation_after_password_check_cannot_upgrade_reviewer_session(self):
        self.rotate_after_authentication_commit()
        with self.application.test_request_context("/portal/review/own/login", method="POST"):
            self.assertEqual(login_reviewer(self.password).id, self.actor_id)
            self.assertEqual(session["portal_reviewer_version"], 1)

    def test_actual_preview_password_cookie_preserves_checked_version_across_concurrent_rotation(self):
        customer = self.preview.customer
        host = preview_hostname(customer.slug)
        browser = self.application.test_client()
        headers = {"X-Website-Slug": customer.slug}
        self.assertEqual(browser.get("/preview/login", base_url="https://" + host, headers=headers).status_code, 401)
        confirmation = browser.get_cookie("preview_form", domain=host).value
        self.rotate_after_authentication_commit()
        response = browser.post(
            "/preview/login", base_url="https://" + host, headers=headers, data={"password": self.password, "confirmation": confirmation}
        )
        self.assertEqual(response.status_code, 303)
        cookie = browser.get_cookie("website_preview", domain=host).value
        self.assertEqual(preview_serializer().loads(cookie)["reviewer_version"], 1)
        self.assertEqual(browser.get("/api/website/authorize", base_url="https://" + host, headers=headers).status_code, 401)
