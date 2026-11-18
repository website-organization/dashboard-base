from email.message import Message

from app.source_http import SourceUnavailable, fetch_public
from app.test_cases.http_fixtures import HttpCase, HttpResponse, address


class SourceRedirectCookieCases(HttpCase):
    def test_redirect_cookies_keep_same_origin_locale_and_do_not_survive_another_fetch(self):
        self.responses = [
            HttpResponse(status=302, headers={"Location": "/", "Set-Cookie": "locale=en; Path=/; Secure; HttpOnly"}),
            HttpResponse(b"Own English page"),
            HttpResponse(b"Own default page"),
        ]
        self.assertEqual(fetch_public("https://own.example.invalid/en")[2], b"Own English page")
        self.assertEqual(self.connections[1].requests[0][2]["Cookie"], "locale=en")
        self.assertEqual(fetch_public("https://own.example.invalid/")[2], b"Own default page")
        self.assertNotIn("Cookie", self.connections[2].requests[0][2])

    def test_redirect_cookies_never_cross_origins_or_reappear_after_returning(self):
        self.answers["other.example.invalid"] = [address("213.165.93.95")]
        for destination in ["https://other.example.invalid/", "http://own.example.invalid/"]:
            self.responses = [
                HttpResponse(status=302, headers={"Location": destination, "Set-Cookie": "locale=en; Domain=example.invalid; Path=/"}),
                HttpResponse(status=302, headers={"Location": "https://own.example.invalid/final"}),
                HttpResponse(b"Own page"),
            ]
            start = len(self.connections)
            with self.subTest(destination=destination):
                fetch_public("https://own.example.invalid/en")
                self.assertNotIn("Cookie", self.connections[start + 1].requests[0][2])
                self.assertNotIn("Cookie", self.connections[start + 2].requests[0][2])

    def test_redirect_cookie_paths_and_bounded_headers_are_enforced(self):
        self.responses = [
            HttpResponse(status=302, headers={"Location": "/outside", "Set-Cookie": "locale=en; Path=/only; Secure"}),
            HttpResponse(b"Own page"),
        ]
        fetch_public("https://own.example.invalid/only/start")
        self.assertNotIn("Cookie", self.connections[1].requests[0][2])
        for count, value in [(21, "en"), (1, "x" * 8193)]:
            response = HttpResponse(status=302)
            response.headers = Message()
            response.headers["Location"] = "/"
            for index in range(count):
                response.headers.add_header("Set-Cookie", f"locale{index}={value}; Path=/")
            self.responses = [response]
            with self.subTest(count=count), self.assertRaises(SourceUnavailable):
                fetch_public("https://own.example.invalid/en")
