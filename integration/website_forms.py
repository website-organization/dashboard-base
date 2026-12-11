from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from app.database import database
from app.models import Job, UpdateRequest, WebsiteBuild, WebsiteFormBackend, WebsiteFormMessage
from app.source_function_access import source_function_authorization
from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.website_form_transfer import source_fingerprint, transferred_source
from integration.website_form_fixtures import WebsiteFormCase


class WebsiteFormCases(WebsiteFormCase):
    def test_function_reader_can_load_its_own_captcha_without_customer_cookie_but_never_submit_or_read_another_build(self):
        current = {"id": "e" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=14)).isoformat(), "payload_sha256": "f" * 64}
        self.build.status = "PUSHED"
        self.build.review = {
            **self.build.review,
            "source": self.original,
            "form_backend_id": self.build.id,
            "source_function_policy": 1,
            "source_tree": self.publication["source_tree"],
            "function_planning": {"source_sha256": "d" * 64},
            "function_execution": {"current": current, "identity": self.publication},
        }
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-form-update", content="Formular aktualisieren")
        database.session.add(update)
        database.session.flush()
        other = WebsiteBuild(customer_id=self.customer.id, update_request_id=update.id, status="PUSHED", review={})
        database.session.add(other)
        database.session.flush()
        other_backend = WebsiteFormBackend(
            build_id=other.id,
            source_sha256=source_fingerprint(self.original),
            contracts=self.backend.contracts,
            enabled=True,
            preview_recipient=self.backend.preview_recipient,
        )
        database.session.add(other_backend)
        database.session.commit()
        authorization = source_function_authorization(self.build, self.customer, self.publication, current)
        reader = self.application.test_client()
        headers = {"Authorization": authorization}
        self.assertEqual(reader.get(self.path + "/challenge.png", base_url=self.base, headers=headers).status_code, 200)
        self.assertEqual(reader.head(self.path + "/challenge.png", base_url=self.base, headers=headers).status_code, 200)
        self.assertEqual(reader.post(self.path, base_url=self.base, headers=headers, data={}).status_code, 401)
        foreign = self.path.replace("/__forms/" + str(self.build.id) + "/", "/__forms/" + str(other.id) + "/")
        self.assertEqual(reader.get(foreign + "/challenge.png", base_url=self.base, headers=headers).status_code, 401)
        self.backend.version += 1
        database.session.commit()
        self.assertEqual(reader.get(self.path + "/challenge.png", base_url=self.base, headers=headers).status_code, 401)
        self.backend.version -= 1
        self.backend.source_sha256 = "c" * 64
        database.session.commit()
        self.assertEqual(reader.get(self.path + "/challenge.png", base_url=self.base, headers=headers).status_code, 401)
        self.assertEqual(database.session.query(WebsiteFormMessage).count(), 0)
        self.assertEqual(database.session.query(Job).filter_by(kind="WEBSITE_FORM_MAIL").count(), 0)

    def test_form_feedback_uses_its_original_page_language_instead_of_the_visitors_browser_language(self):
        self.backend.contracts = {self.key: {**self.backend.contracts[self.key], "language": "de-DE"}}
        database.session.commit()
        self.challenge()
        invalid = self.submit(f_sicherheitscode="WRONG")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.headers["Content-Language"], "de")
        self.assertIn("Bitte prüfen Sie Ihre Eingabe", invalid.text)
        accepted = self.submit()
        self.assertEqual(accepted.status_code, 303)
        receipt = self.client.get(accepted.location, base_url=self.base, headers={"Accept-Language": "fr"})
        self.assertEqual(receipt.headers["Content-Language"], "de")
        self.assertIn("Ihre Nachricht wurde entgegengenommen", receipt.text)

    def test_legacy_form_feedback_recovers_a_unique_original_language_without_guessing_ambiguous_pages(self):
        self.backend.contracts = {self.key: {"form": deepcopy(self.original["pages"][0]["forms"][0])}}
        for language in ["de", "en", "fr", "es", "ru"]:
            source = deepcopy(self.original)
            source["pages"][0]["language"] = language
            self.build.review = {"source": source}
            self.backend.source_sha256 = source_fingerprint(source)
            database.session.commit()
            response = self.client.get(self.path + "/receipt/missing", base_url=self.base, headers={"Accept-Language": "en"})
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.headers["Content-Language"], language)
        source["pages"].append({**deepcopy(source["pages"][0]), "language": "de"})
        self.build.review = {"source": source}
        database.session.commit()
        response = self.client.get(self.path + "/receipt/missing", base_url=self.base, headers={"Accept-Language": "fr"})
        self.assertEqual(response.headers["Content-Language"], "fr")
        self.assertEqual(database.session.query(WebsiteFormMessage).count(), 0)

    def test_authenticated_native_cookie_challenge_queues_fixed_recipient_and_replay_is_idempotent(self):
        challenge = self.challenge()
        self.assertIn("HttpOnly", challenge.headers["Set-Cookie"])
        self.assertIn("Secure", challenge.headers["Set-Cookie"])
        self.assertIn("SameSite=Strict", challenge.headers["Set-Cookie"])
        self.assertNotIn("X-Website-Form-Verification-Code", challenge.headers)
        self.assertEqual(challenge.headers["Cache-Control"], "no-store")
        response = self.submit()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.client.get(response.location, base_url=self.base).status_code, 200)
        self.assertEqual(self.submit().status_code, 303)
        repeated = self.client.post(self.path, json={"f_sicherheitscode": "AAAAAA"}, base_url=self.base, headers={"Origin": self.base})
        self.assertEqual(repeated.status_code, 303)
        message = database.session.query(WebsiteFormMessage).one()
        self.assertEqual(message.recipient, "own-preview@example.invalid")
        self.assertEqual(message.fields, {"email": "own-visitor@example.invalid", "nachricht": "Own message äöü <safe>"})
        self.assertEqual(database.session.query(Job).filter_by(kind="WEBSITE_FORM_MAIL").count(), 1)

    def test_wrong_code_honeypot_unregistered_fields_invalid_email_and_foreign_origin_do_not_queue_mail(self):
        self.challenge()
        for changes in [{"f_sicherheitscode": "WRONG"}, {"website_url": "bot"}, {"recipient": "other@example.invalid"}, {"email": "bad\r\nBcc:x"}]:
            with self.subTest(changes=changes):
                self.assertEqual(self.submit(**changes).status_code, 400)
        response = self.client.post(self.path, data={"f_sicherheitscode": "AAAAAA"}, base_url=self.base, headers={"Origin": "https://other.invalid"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.submit(f_sicherheitscode="WRONG").status_code, 400)
        self.assertEqual(self.submit(f_sicherheitscode="WRONG").status_code, 429)
        self.assertEqual(database.session.query(WebsiteFormMessage).count(), 0)

    def test_anonymous_and_wrong_host_requests_fail_and_publication_change_invalidates_challenge(self):
        self.assertEqual(self.application.test_client().get(self.path + "/challenge.png", base_url=self.base).status_code, 401)
        self.assertEqual(self.client.get(self.path + "/challenge.png", base_url="https://other.invalid").status_code, 403)
        self.challenge()
        self.publication["sequence"] = 2
        self.assertEqual(self.submit().status_code, 403)
        self.assertEqual(database.session.query(WebsiteFormMessage).count(), 0)

    def test_source_transfer_requires_exact_approved_source_and_keeps_frozen_original_unchanged(self):
        original = deepcopy(self.original)
        progress = SimpleNamespace(build_id=self.build.id, state={"source": self.original, "form_backend_id": self.backend.build_id})
        with self.assertRaises(SourceFunctionUnavailable):
            check_source_functions(self.original)
        transferred = transferred_source(progress)
        self.assertIsNone(check_source_functions(transferred))
        self.assertIn(self.path, transferred["pages"][0]["forms"][0]["action"])
        self.assertEqual(self.original, original)
        self.original["pages"][0]["forms"][0]["fields"][0]["name"] = "changed"
        with self.assertRaises(SourceFunctionUnavailable):
            transferred_source(progress)
