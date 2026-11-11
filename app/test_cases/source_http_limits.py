import gzip
import http.client

from app.source_http import SourceUnavailable, fetch_public
from app.test_cases.http_fixtures import HttpCase, HttpResponse, address


class SourceHttpLimitCases(HttpCase):
    def test_source_plain_and_decompressed_sizes_are_bounded_at_exact_limit(self):
        for size in [31, 32, 33]:
            for encoding in ["identity", "gzip", "x-gzip"]:
                content = b"x" * size if encoding == "identity" else gzip.compress(b"x" * size)
                self.responses = [HttpResponse(content, headers={"Content-Encoding": encoding}, chunk=3)]
                with self.subTest(size=size, encoding=encoding):
                    if size > 32:
                        with self.assertRaises(SourceUnavailable):
                            fetch_public("https://own.example.invalid/", maximum_bytes=32, allow_gzip=True)
                    else:
                        self.assertEqual(fetch_public("https://own.example.invalid/", maximum_bytes=32, allow_gzip=True)[2], b"x" * size)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_truncated_or_invalid_gzip_never_becomes_partial_source_success(self):
        compressed = gzip.compress(b"Own source bytes", mtime=0)
        damaged = compressed[:10] + b"\xff" * 8 + compressed[-8:]
        for content in [b"not gzip", compressed[:-5], damaged]:
            self.responses = [HttpResponse(content, headers={"Content-Encoding": "gzip"})]
            with self.subTest(bytes=len(content)), self.assertRaises(SourceUnavailable):
                fetch_public("https://own.example.invalid/", allow_gzip=True)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_redirects_revalidate_dns_and_are_bounded_without_leaking_open_connections(self):
        self.answers["private.example.invalid"] = [address("127.0.0.1")]
        self.responses = [HttpResponse(status=302, headers={"Location": "https://private.example.invalid/"})]
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/")
        self.assertEqual(len(self.connections), 1)
        self.assertTrue(self.connections[0].closed)
        self.responses = [HttpResponse(status=302, headers={"Location": "/own-next#ignored"}) for _ in range(5)] + [HttpResponse(b"Own final")]
        self.assertEqual(fetch_public("http://own.example.invalid/")[2], b"Own final")
        self.responses = [HttpResponse(status=302, headers={"Location": "/own-next"}) for _ in range(6)]
        before = len(self.connections)
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/")
        self.assertEqual(len(self.connections) - before, 6)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_source_protocol_status_redirect_and_transport_errors_close_every_connection(self):
        for response in [
            HttpResponse(status=404),
            HttpResponse(headers={"Content-Encoding": "br"}),
            HttpResponse(headers={"Content-Encoding": "gzip"}),
            HttpResponse(status=302, headers={}),
            HttpResponse(status=301, headers={"Location": "https://own.example.invalid/a\nb"}),
            HttpResponse(failure=OSError("Own read failed")),
            HttpResponse(failure=http.client.IncompleteRead(b"own")),
        ]:
            self.responses = [response]
            with self.subTest(status=response.status, headers=response.headers), self.assertRaises(SourceUnavailable):
                fetch_public("https://own.example.invalid/")
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_source_deadline_is_enforced_before_connect_and_while_reading(self):
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/", timeout=0)
        self.assertEqual(self.connections, [])
        self.read_delay = 2
        self.responses = [HttpResponse(b"Own body needing several reads", chunk=1)]
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/", timeout=5)
        self.assertTrue(self.connections[-1].closed)
