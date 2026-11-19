from app.database import database
from app.source_function_inventory import inventory_digest
from app.website_form_verification import form_verification_serializer
from integration.form_verification_fixtures import FormVerificationCase


class FormVerificationCases(FormVerificationCase):
    def test_technical_submission_validates_real_captcha_and_fields_without_saving_messages_or_queuing_mail(self):
        self.prepare_reader()
        response = self.verify()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Language"], "en")
        proof = form_verification_serializer().loads(response.headers["X-Website-Form-Verification"])
        expected = {"email": "own-visitor@example.invalid", "nachricht": "Eigene Prüfung"}
        self.assertEqual(proof["fields_sha256"], inventory_digest(expected))
        for name, value in {
            "build_id": self.build.id,
            "key": self.key,
            "backend_version": self.backend.version,
            "source_sha256": self.backend.source_sha256,
            "task_id": self.current["id"],
            "payload_sha256": self.current["payload_sha256"],
            "publication": self.publication,
        }.items():
            self.assertEqual(proof[name], value)
        self.assert_no_messages()
        self.assertEqual(self.client.post(self.path, data={}, base_url=self.base, headers=self.headers).status_code, 401)
        self.assert_no_messages()

    def test_verification_rejects_missing_or_stale_function_authorization_and_invalid_real_form_values(self):
        self.prepare_reader()
        self.assertEqual(self.client.post(self.path + "/verify", data={}, base_url=self.base).status_code, 401)
        for values in [{"email": "invalid"}, {"f_sicherheitscode": "WRONG"}, {"recipient": "foreign@example.invalid"}]:
            with self.subTest(values=values):
                response = self.verify(**values)
                self.assertEqual(response.status_code, 400)
                self.assertNotIn("X-Website-Form-Verification", response.headers)
        self.backend.version += 1
        database.session.commit()
        self.assertEqual(self.verify().status_code, 401)
        self.assert_no_messages()
