import json
import urllib.error
import urllib.request

from app.gmail_http import NoRedirect, google_request
from app.mail_errors import MailProviderError
from app.test_cases.google_http_fixtures import GoogleHttpCase, ProviderResponse


class GoogleTransportCases(GoogleHttpCase):
    def test_google_request_uses_direct_nonredirecting_transport_and_exact_json(self):
        response = self.reply(b'{"own":"response"}')
        body = {"own": "Inhalt äöü", "nested": {"value": True}}
        result = google_request("https://gmail.googleapis.com/gmail/v1/users/me/drafts", body, "own-inert-token", "POST")
        self.assertEqual(result, {"own": "response"})
        request, timeout = self.requests[0]
        self.assertEqual((request.full_url, request.get_method(), timeout), ("https://gmail.googleapis.com/gmail/v1/users/me/drafts", "POST", 25))
        self.assertEqual(request.get_header("Authorization"), "Bearer own-inert-token")
        self.assertEqual(request.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(request.data), body)
        self.assertEqual(response.read_sizes, [12 * 1024 * 1024 + 1])
        self.assertTrue(response.closed)
        handlers = self.handlers[0]
        self.assertIsInstance(handlers[0], urllib.request.ProxyHandler)
        self.assertEqual(handlers[0].proxies, {})
        self.assertIsInstance(handlers[1], NoRedirect)
        self.assertIsNone(handlers[1].redirect_request(request, None, 302, "Own redirect", {}, "https://foreign.example.invalid/"))

    def test_google_response_requires_bounded_json_object_and_closes_every_response(self):
        minimal = b'{"own":"value"}'
        for size in [12 * 1024 * 1024 - 1, 12 * 1024 * 1024, 12 * 1024 * 1024 + 1]:
            response = self.reply(minimal + b" " * (size - len(minimal)))
            with self.subTest(size=size):
                if size > 12 * 1024 * 1024:
                    with self.assertRaises(MailProviderError):
                        google_request("https://gmail.googleapis.com/own")
                else:
                    self.assertEqual(google_request("https://gmail.googleapis.com/own"), {"own": "value"})
                self.assertTrue(response.closed)
        for content in [b"{", b"[]", b"null", b'"own"', b"\xff"]:
            response = self.reply(content)
            with self.subTest(content=content), self.assertRaises(MailProviderError) as failed:
                google_request("https://gmail.googleapis.com/own")
            self.assertIsNone(failed.exception.status)
            self.assertTrue(response.closed)
        response = self.reply(b"")
        self.assertEqual(google_request("https://gmail.googleapis.com/own"), {})
        self.assertTrue(response.closed)

    def test_google_http_errors_preserve_status_without_returning_sensitive_body_or_following_redirect(self):
        for code in [302, 400, 401, 403, 429, 503]:
            private = ProviderResponse(b"Own sensitive provider body")
            self.replies = [urllib.error.HTTPError("https://gmail.googleapis.com/own", code, "Own provider failure", {}, private)]
            before = len(self.requests)
            with self.subTest(code=code), self.assertRaises(MailProviderError) as failed:
                google_request("https://gmail.googleapis.com/own", token="own-inert-token")
            self.assertEqual(failed.exception.status, code)
            self.assertNotIn("sensitive", str(failed.exception))
            self.assertEqual(len(self.requests) - before, 1)
            self.assertTrue(private.closed)
        self.replies = [urllib.error.URLError("Own connection failure")]
        with self.assertRaises(MailProviderError) as failed:
            google_request("https://gmail.googleapis.com/own")
        self.assertIsNone(failed.exception.status)
