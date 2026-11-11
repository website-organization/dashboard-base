import json
import urllib.error
from urllib.parse import parse_qs

from app.gmail_http import refresh_access, token_request
from app.mail_errors import MailProviderError
from app.test_cases.google_http_fixtures import GoogleHttpCase, ProviderResponse


class OAuthTransportCases(GoogleHttpCase):
    def test_oauth_refresh_uses_only_expected_fields_and_fixed_form_endpoint(self):
        credentials = {"client_id": "own-client", "client_secret": "own-secret", "refresh_token": "own-refresh", "email": "own@example.invalid"}
        original = dict(credentials)
        response = self.reply(b'{"access_token":"own-access","expires_in":3600}')
        self.assertEqual(refresh_access(credentials), "own-access")
        request, timeout = self.requests[0]
        self.assertEqual((request.full_url, request.get_method(), timeout), ("https://oauth2.googleapis.com/token", "POST", 25))
        self.assertEqual(request.get_header("Content-type"), "application/x-www-form-urlencoded")
        self.assertIsNone(request.get_header("Authorization"))
        self.assertEqual(
            parse_qs(request.data.decode()),
            {
                "client_id": ["own-client"],
                "client_secret": ["own-secret"],
                "refresh_token": ["own-refresh"],
                "grant_type": ["refresh_token"],
            },
        )
        self.assertEqual(response.read_sizes, [65537])
        self.assertTrue(response.closed)
        self.assertEqual(credentials, original)

    def test_oauth_token_response_requires_nonempty_string_and_exact_byte_limit(self):
        minimal = b'{"access_token":"own-access"}'
        for size in [65535, 65536, 65537]:
            response = self.reply(minimal + b" " * (size - len(minimal)))
            with self.subTest(size=size):
                if size > 65536:
                    with self.assertRaises(MailProviderError):
                        token_request({"own": "field"})
                else:
                    self.assertEqual(token_request({"own": "field"})["access_token"], "own-access")
                self.assertTrue(response.closed)
        for value in [None, [], {}, {"access_token": ""}, {"access_token": None}, {"access_token": True}, {"access_token": []}]:
            response = self.reply(json.dumps(value).encode())
            with self.subTest(value=value), self.assertRaises(MailProviderError):
                token_request({"own": "field"})
            self.assertTrue(response.closed)
        for content in [b"", b"{", b"\xff"]:
            response = self.reply(content)
            with self.subTest(content=content), self.assertRaises(MailProviderError):
                token_request({"own": "field"})
            self.assertTrue(response.closed)

    def test_oauth_http_status_and_connection_failure_are_normalized_and_closed(self):
        for code in [302, 400, 401, 429, 503]:
            body = ProviderResponse(b"Own sensitive token body")
            self.replies = [urllib.error.HTTPError("https://oauth2.googleapis.com/token", code, "Own error", {}, body)]
            with self.subTest(code=code), self.assertRaises(MailProviderError) as failed:
                token_request({"client_secret": "own-secret"})
            self.assertEqual(failed.exception.status, code)
            self.assertNotIn("sensitive", str(failed.exception))
            self.assertTrue(body.closed)
        self.replies = [OSError("Own connection failure")]
        with self.assertRaises(MailProviderError) as failed:
            token_request({"own": "field"})
        self.assertIsNone(failed.exception.status)
