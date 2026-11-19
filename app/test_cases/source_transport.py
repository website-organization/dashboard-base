import socket
import ssl

from app.source_http import SourceUnavailable, fetch_public, pinned_connection, public_address
from app.test_cases.http_fixtures import HttpCase, HttpResponse, address, framed_response


class SourceTransportCases(HttpCase):
    def test_optional_download_metadata_comes_only_from_the_complete_final_response(self):
        self.responses = [
            HttpResponse(status=302, headers={"Location": "/final.pdf", "Content-Disposition": 'attachment; filename="wrong.pdf"'}),
            HttpResponse(b"Own file", headers={"Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="Original.pdf"'}),
        ]
        metadata = {}
        self.assertEqual(fetch_public("https://own.example.invalid/start", response_metadata=metadata)[2], b"Own file")
        self.assertEqual(metadata, {"content_disposition": 'attachment; filename="Original.pdf"'})
        self.responses = [HttpResponse(status=403, headers={"Content-Disposition": 'attachment; filename="unread.pdf"'})]
        metadata = {}
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/blocked", response_metadata=metadata)
        self.assertEqual(metadata, {})

    def test_public_source_url_rejects_credentials_private_mixed_and_mapped_dns_targets(self):
        for value in [
            None,
            True,
            "",
            "file:///own",
            "http://localhost/",
            "http://own.local/",
            "http://own.internal/",
            "https://own.example.invalid:0/",
            "https://own.example.invalid:444/",
            "https://own.example.invalid/a b",
            "https://own:password@own.example.invalid/",
            "https://own.example.invalid/\x7f",
            "https://[broken/",
        ]:
            with self.subTest(url=value), self.assertRaises(SourceUnavailable):
                public_address(value)
        self.assertEqual(self.lookups, [])
        for ip in ["127.0.0.1", "10.0.0.1", "169.254.169.254", "224.0.0.1", "::1", "fc00::1", "::ffff:127.0.0.1"]:
            self.answers["own.example.invalid"] = [address(), address(ip)]
            with self.subTest(ip=ip), self.assertRaises(SourceUnavailable):
                public_address("https://own.example.invalid/")
        self.answers["own.example.invalid"] = []
        with self.assertRaises(SourceUnavailable):
            public_address("https://own.example.invalid/")
        self.answers["own.example.invalid"] = socket.gaierror("Own missing DNS")
        with self.assertRaises(SourceUnavailable):
            public_address("https://own.example.invalid/")

    def test_public_dns_checks_all_answers_before_limiting_connection_candidates_and_normalizes_idna(self):
        self.answers["xn--mnich-kva.example.invalid"] = [address()]
        parsed, host, port, answers = public_address("https://Münich.example.invalid./own")
        self.assertEqual((host, port, parsed.path, len(answers)), ("xn--mnich-kva.example.invalid", 443, "/own", 1))
        for ip in ["2606:4700:4700::1111", "::ffff:213.165.93.96"]:
            self.answers["own.example.invalid"] = [address(ip)]
            with self.subTest(public_ipv6=ip):
                self.assertEqual(public_address("https://own.example.invalid/")[3][0][0], socket.AF_INET6)
        self.answers["own.example.invalid"] = [address("213.165.93." + str(index)) for index in range(90, 96)]
        self.assertEqual(len(public_address("https://own.example.invalid/")[3]), 4)
        self.answers["own.example.invalid"].append(address("127.0.0.1"))
        with self.assertRaises(SourceUnavailable):
            public_address("https://own.example.invalid/")
        for size in [4095, 4096, 4097]:
            self.answers["own.example.invalid"] = [address()]
            value = "https://own.example.invalid/"
            value += "a" * (size - len(value))
            with self.subTest(size=size):
                if size > 4096:
                    with self.assertRaises(SourceUnavailable):
                        public_address(value)
                else:
                    self.assertEqual(public_address(value)[1], "own.example.invalid")

    def test_pinned_connection_retries_only_validated_addresses_and_closes_failed_sockets(self):
        self.connect_failures = 1
        addresses = [address("213.165.93.95"), address()]
        stream = pinned_connection(addresses)(("ignored-rebinding.example.invalid", 443), 3, ("127.0.0.1", 0))
        self.assertEqual(self.lookups, [])
        self.assertTrue(self.sockets[0].closed)
        self.assertIs(stream, self.sockets[1])
        self.assertEqual(stream.destinations, [("213.165.93.96", 443)])
        self.assertEqual(stream.bindings, [("127.0.0.1", 0)])
        self.connect_failures = 2
        with self.assertRaises(SourceUnavailable):
            pinned_connection(addresses)(("ignored.example.invalid", 443), 3)
        self.assertTrue(all(socket.closed for socket in self.sockets[2:]))

    def test_actual_http_framing_requires_declared_body_to_be_complete(self):
        self.responses = [framed_response(b"Own complete body")]
        self.assertEqual(fetch_public("https://own.example.invalid/")[2], b"Own complete body")
        self.responses = [framed_response(b"Own partial", length=100)]
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://own.example.invalid/")
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_source_fetch_uses_checked_host_tls_path_encoding_and_bounded_chunks(self):
        self.responses = [HttpResponse(b"Own body", chunk=2)]
        result = fetch_public("https://own.example.invalid/ä?value=ö#private-fragment", maximum_bytes=32)
        self.assertEqual(result, ("https://own.example.invalid/ä?value=ö", "text/html", b"Own body"))
        connection = self.connections[0]
        self.assertEqual((connection.host, connection.port), ("own.example.invalid", 443))
        self.assertTrue(connection.context.check_hostname)
        self.assertEqual(connection.context.verify_mode, ssl.CERT_REQUIRED)
        method, path, headers = connection.requests[0]
        self.assertEqual((method, path), ("GET", "/%C3%A4?value=%C3%B6"))
        self.assertEqual(headers["Accept-Encoding"], "identity")
        self.assertEqual(self.sockets[0].destinations, [("213.165.93.96", 443)])
        self.assertEqual(self.lookups, [("own.example.invalid", 443)])
        self.assertTrue(connection.closed)
        self.assertTrue(all(0 < timeout <= 10 for timeout in self.sockets[0].timeouts))
