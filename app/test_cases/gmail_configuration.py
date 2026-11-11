from app.gmail_credentials import gmail_credentials, gmail_scopes
from app.mail_errors import MailConfigurationError
from app.test_cases.credential_fixtures import CredentialCase


class GmailConfigurationCases(CredentialCase):
    def setUp(self):
        super().setUp()
        self.configuration = {
            "client_id": "own-test-client",
            "client_secret": "own-not-a-secret",
            "refresh_token": "own-not-a-token",
            "email": "own@example.invalid",
            "scopes": sorted(gmail_scopes),
        }
        self.application.config["GMAIL_CREDENTIALS_FILE"] = str(self.path)
        self.save(self.configuration)

    def test_gmail_configuration_requires_all_nonempty_fields_and_declared_read_compose_scopes(self):
        self.assertEqual(gmail_credentials(), self.configuration)
        for field in ["client_id", "client_secret", "refresh_token", "email"]:
            for value in [None, "", " ", False, []]:
                self.save({**self.configuration, field: value})
                with self.subTest(field=field, value=value), self.assertRaises(MailConfigurationError):
                    gmail_credentials()
        for scopes in [None, [], {}, True, ["foreign"], [True], list(gmail_scopes)[:1]]:
            self.save({**self.configuration, "scopes": scopes})
            with self.subTest(scopes=scopes), self.assertRaises(MailConfigurationError):
                gmail_credentials()
        self.save({**self.configuration, "scopes": [*self.configuration["scopes"], "own-extra-scope"]})
        self.assertIn("own-extra-scope", gmail_credentials()["scopes"])

    def test_gmail_configuration_private_files_have_exact_byte_limit_and_safe_permissions(self):
        for mode, accepted in [(0o600, True), (0o640, True), (0o644, False), (0o660, False), (0o700, False)]:
            self.path.chmod(mode)
            with self.subTest(mode=oct(mode)):
                if accepted:
                    self.assertEqual(gmail_credentials()["email"], "own@example.invalid")
                else:
                    with self.assertRaises(MailConfigurationError):
                        gmail_credentials()
        self.path.chmod(0o600)
        content = self.path.read_bytes()
        for size in [65535, 65536, 65537]:
            self.path.write_bytes(content + b" " * (size - len(content)))
            with self.subTest(bytes=size):
                if size > 65536:
                    with self.assertRaises(MailConfigurationError):
                        gmail_credentials()
                else:
                    self.assertEqual(gmail_credentials()["client_id"], "own-test-client")

    def test_gmail_missing_malformed_or_non_object_configuration_fails_without_returning_credentials(self):
        self.application.config["GMAIL_CREDENTIALS_FILE"] = None
        with self.assertRaises(MailConfigurationError):
            gmail_credentials()
        self.application.config["GMAIL_CREDENTIALS_FILE"] = str(self.path)
        for content in [b"{", b"\xff", b"[]", b"null"]:
            self.path.write_bytes(content)
            with self.subTest(content=content), self.assertRaises(MailConfigurationError):
                gmail_credentials()
        self.path.unlink()
        with self.assertRaises(MailConfigurationError):
            gmail_credentials()
