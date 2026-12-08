from html import unescape
from unittest.mock import patch

from app.database import database
from app.models import PortalRequest
from app.preview_approval_state import latest_build
from integration.reviewer_fixtures import ReviewerAccessCase


class ReviewDraftCases(ReviewerAccessCase):
    def test_conflicting_submission_retains_text_and_request_key_with_fresh_build_context(self):
        self.assertEqual(self.login(self.password).status_code, 303)
        prompt = 'Bitte das Bild ändern.\n</textarea><script>alert("draft")</script> & Text erhalten.'
        key = "a" * 32
        for expected, status in ((2147483647, 409), ("invalid", 400)):
            with self.subTest(expected=expected):
                response = self.browser.post(
                    self.route + "/changes", data={"csrf_token": self.csrf(), "build_id": expected, "prompt": prompt, "request_key": key}
                )
                self.assertEqual(response.status_code, status)
                self.assertIn(prompt, unescape(response.data.decode()))
                self.assertIn(f'name="request_key" value="{key}"'.encode(), response.data)
                self.assertIn(b'data-live-edited="true"', response.data)
                build = latest_build(self.customer)
                self.assertIn(f'name="build_id" value="{build.id if build else 0}"'.encode(), response.data)
                self.assertNotIn(b'<script>alert("draft")</script>', response.data)
        self.assertEqual(database.session.query(PortalRequest).count(), 0)

    def test_successful_submission_redirects_without_carrying_a_draft_into_the_next_form(self):
        self.assertEqual(self.login(self.password).status_code, 303)
        with patch("app.routes.portal_review.change_review_demo") as change:
            response = self.browser.post(
                self.route + "/changes", data={"csrf_token": self.csrf(), "build_id": "0", "prompt": "Own submitted change", "request_key": "b" * 32}
            )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(change.call_args.args[-2:], ("Own submitted change", "b" * 32))
        page = self.browser.get(response.location)
        self.assertNotIn(b"Own submitted change", page.data)
        self.assertIn(b'data-live-edited="false"', page.data)
