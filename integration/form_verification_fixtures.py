from datetime import UTC, datetime, timedelta

from app.database import database
from app.models import Job, WebsiteFormMessage
from app.source_function_access import source_function_authorization
from app.source_function_inventory import inventory_digest
from integration.website_form_fixtures import WebsiteFormCase


class FormVerificationCase(WebsiteFormCase):
    def prepare_reader(self):
        self.current = {"id": "e" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=14)).isoformat(), "payload_sha256": "f" * 64}
        self.build.status = "PUSHED"
        self.build.review = {
            **self.build.review,
            "source": self.original,
            "form_backend_id": self.build.id,
            "source_function_policy": 1,
            "source_tree": self.publication["source_tree"],
            "function_planning": {"source_sha256": inventory_digest(self.original)},
            "function_execution": {"current": self.current, "identity": self.publication},
        }
        database.session.commit()
        authorization = source_function_authorization(self.build, self.customer, self.publication, self.current)
        self.headers = {"Authorization": authorization, "Origin": self.base}
        response = self.client.get(self.path + "/challenge.png", base_url=self.base, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Website-Form-Verification-Code"], "AAAAAA")
        self.clock.return_value += 3

    def verify(self, **values):
        supplied = {"email": "own-visitor@example.invalid", "nachricht": "Eigene Prüfung", "f_sicherheitscode": "AAAAAA", **values}
        return self.client.post(self.path + "/verify", data=supplied, base_url=self.base, headers=self.headers)

    def assert_no_messages(self):
        self.assertEqual(database.session.query(WebsiteFormMessage).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="WEBSITE_FORM_MAIL").count(), 0)
