import hashlib
import ssl

from app.site_health_http import inspect_site, probe_site
from app.source_http import SourceUnavailable
from app.test_cases.http_fixtures import HttpCase, framed_response


def response(body=b"<p>Own healthy website</p>", status=200, location=None, length=None):
    value = framed_response(body, length)
    value.status = status
    value.headers["X-Website-Release"] = "own-version"
    if location is not None:
        value.headers["Location"] = location
    return value


class SiteHealthTransportCases(HttpCase):
    def test_health_requires_complete_declared_http_body_before_success_or_hash(self):
        self.responses = [response(length=100)]
        with self.assertRaises(SourceUnavailable):
            probe_site("https://own.example.invalid/")
        self.assertTrue(self.connections[-1].closed)

    def test_health_uses_pinned_verified_tls_and_sends_credentials_only_on_https(self):
        content = b"<p>Own healthy website</p>"
        self.responses = [response(content)]
        result = probe_site("https://own.example.invalid/", "Basic OwnControlledValue")
        self.assertEqual(result["status"], 200)
        self.assertTrue(result["html"])
        self.assertEqual(result["release"], "own-version")
        self.assertEqual(result["content_sha256"], hashlib.sha256(content).hexdigest())
        connection = self.connections[-1]
        self.assertTrue(connection.context.check_hostname)
        self.assertEqual(connection.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertEqual(connection.requests[0][2]["Authorization"], "Basic OwnControlledValue")
        self.assertEqual(self.sockets[-1].destinations, [("213.165.93.96", 443)])
        with self.assertRaises(SourceUnavailable):
            probe_site("http://own.example.invalid/", "Basic OwnControlledValue")
        self.assertEqual(len(self.connections), 1)
        self.assertTrue(connection.closed)

    def test_health_content_limit_and_mime_do_not_hash_oversized_or_non_successful_bodies(self):
        for size in [1048575, 1048576, 1048577]:
            content = b"x" * size
            self.responses = [response(content)]
            with self.subTest(bytes=size):
                result = probe_site("https://own.example.invalid/")
                self.assertEqual(result["html"], size <= 1048576)
                expected = hashlib.sha256(content).hexdigest() if size <= 1048576 else None
                self.assertEqual(result["content_sha256"], expected)
        for status, mime, body in [(200, "application/json", b"{}"), (200, "text/html", b""), (403, "text/html", b"<p>Own denied</p>")]:
            value = response(body, status=status)
            value.headers.replace_header("Content-Type", mime)
            self.responses = [value]
            with self.subTest(status=status, mime=mime):
                result = probe_site("https://own.example.invalid/")
                self.assertFalse(result["html"])
                if status != 200:
                    self.assertIsNone(result["content_sha256"])
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_health_requires_same_origin_root_redirect_and_expected_anonymous_status(self):
        for location in [
            "https://own.example.invalid/",
            "https://other.example.invalid/",
            "http://own.example.invalid/",
            "https://own.example.invalid/path",
            "https://own:password@own.example.invalid/",
            "https://own.example.invalid/?own=query",
            "https://own.example.invalid/#fragment",
            "https://own.example.invalid:invalid/",
        ]:
            self.responses = [response(status=301, location=location), response(status=401), response()]
            with self.subTest(location=location):
                result = inspect_site("https://own.example.invalid/", "Basic OwnControlledValue")
                valid = location == "https://own.example.invalid/"
                self.assertEqual(result["status"], "PASSED" if valid else "FAILED")
                self.assertEqual(result["failures"], [] if valid else ["HTTP_REDIRECT_FAILED"])
                self.assertNotIn("Authorization", self.connections[-3].requests[0][2])
                self.assertNotIn("Authorization", self.connections[-2].requests[0][2])
                self.assertIn("Authorization", self.connections[-1].requests[0][2])
        self.responses = [response(status=200), response(status=200), response(status=503)]
        result = inspect_site("https://own.example.invalid/", "Basic OwnControlledValue")
        self.assertEqual(result["failures"], ["HTTP_REDIRECT_FAILED", "HTTPS_CONTENT_FAILED", "PREVIEW_AUTH_FAILED"])
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_health_anonymous_probe_is_reused_and_partial_tls_body_is_failed_not_passed(self):
        self.responses = [response(status=308, location="https://own.example.invalid/"), response()]
        result = inspect_site("https://own.example.invalid/")
        self.assertEqual(result["status"], "PASSED")
        self.assertIs(result["responses"]["https"], result["responses"]["https_anonymous"])
        self.assertEqual(len(self.connections), 2)
        self.responses = [response(status=308, location="https://own.example.invalid/"), response(length=100)]
        result = inspect_site("https://own.example.invalid/")
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["failures"], ["HTTPS_CONTENT_FAILED"])
        self.assertIsNone(result["responses"]["https"]["status"])
