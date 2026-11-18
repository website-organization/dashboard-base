import json
import os
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from app.database import database
from app.job_deferred import JobDeferred
from app.models import Target
from app.source_function_access import valid_source_function_authorization
from app.test_cases.source_function_review import own_function_review
from app.website_preview import PreviewUnavailable, check_preview
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualSourceFunctionAccessCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_preview(self)
        template, _ = own_function_review()
        template.pop("source_functions")
        template["source_tree"] = self.selected.publication["source_tree"]
        self.selected.build.review = {**self.selected.build.review, **template}
        database.session.commit()
        requests, responses = self.directory / "requests", self.directory / "responses"
        requests.mkdir(mode=0o770)
        responses.mkdir(mode=0o770)
        self.application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
        with self.assertRaises(JobDeferred):
            check_preview({"build_id": self.selected.build.id})
        current = self.selected.build.review["function_execution"]["current"]
        request = json.loads((requests / (current["id"] + ".json")).read_text())
        self.authorization = request["authorization"]
        self.token = self.authorization.removeprefix("Functions ")
        self.expires = datetime.fromisoformat(current["expires_at"])

    def test_automatic_function_access_is_bound_to_own_active_task_publication_and_current_consent_without_admin_rights(self):
        selected = self.selected
        self.assertTrue(valid_source_function_authorization(selected.customer, selected.publication, self.token))
        client = self.application.test_client()
        headers = {"X-Website-Slug": selected.customer.slug, "Authorization": self.authorization}
        self.assertEqual(client.get("/api/website/authorize", headers=headers).status_code, 204)
        self.assertEqual(
            client.get("/api/website/authorize", headers={**headers, "Authorization": self.authorization + "-tampered"}).status_code, 401
        )
        self.assertIn(client.get("/api/admin/customers", headers={"Authorization": self.authorization}).status_code, [401, 403])
        self.assertFalse(valid_source_function_authorization(selected.customer, {**selected.publication, "sequence": 2}, self.token))
        self.assertFalse(valid_source_function_authorization(selected.customer, {**selected.publication, "source_tree": "f" * 40}, self.token))
        original = deepcopy(selected.build.review)
        changed = deepcopy(original)
        changed["function_execution"]["current"]["id"] = "../../foreign"
        selected.build.review = changed
        database.session.commit()
        with self.assertRaises(PreviewUnavailable):
            check_preview({"build_id": selected.build.id})
        selected.build.review = original
        database.session.commit()
        target = database.session.get(Target, selected.customer.target_id)
        target.email_approved = False
        database.session.commit()
        self.assertFalse(valid_source_function_authorization(selected.customer, selected.publication, self.token))

    def test_function_access_stops_at_its_exact_expiration_boundary_without_extending_an_existing_request(self):
        class Clock(datetime):
            fixed = self.expires

            @classmethod
            def now(cls, timezone=None):
                return cls.fixed.astimezone(timezone or UTC)

        for offset, allowed in [(-1, True), (0, False), (1, False)]:
            Clock.fixed = self.expires + timedelta(microseconds=offset)
            with self.subTest(offset=offset), patch("app.source_function_access.datetime", Clock):
                actual = valid_source_function_authorization(self.selected.customer, self.selected.publication, self.token)
                self.assertEqual(actual, allowed)
