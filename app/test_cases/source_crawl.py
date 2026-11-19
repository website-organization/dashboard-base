import hashlib

from app.probe_protocol import source_result
from app.source_crawl import collect_source, source_document
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_pages
from app.source_routes import page_routes
from app.test_cases.http_fixtures import HttpCase, HttpResponse, address


class SourceCrawlCases(HttpCase):
    def test_original_body_hash_does_not_create_conflicting_routes_for_semantically_identical_aliases(self):
        first = b'<html lang="de"><p>Original</p><a href="/alias">Weiter</a></html>'
        second = b'<html lang="de">\n <p>Original</p>\n <a href="/alias">Weiter</a>\n</html>'
        self.responses = [HttpResponse(first), HttpResponse(second)]
        source = collect_source("https://own.example.invalid/")
        self.assertEqual(len(source["pages"]), 1)
        routes = page_routes(source)
        self.assertEqual(routes["https://own.example.invalid/alias"], "index.html")
        self.assertEqual(routes["https://own.example.invalid/"], "index.html")
        self.assertEqual(source["pages"][0]["document_sha256"], hashlib.sha256(first).hexdigest())

    def test_crawl_keeps_cookie_selected_language_variants_when_final_urls_match(self):
        self.responses = [
            HttpResponse(b'<html lang="de"><p>Willkommen</p><a href="/en">English</a></html>'),
            HttpResponse(status=302, headers={"Location": "/", "Set-Cookie": "locale=en; Path=/; Secure; HttpOnly"}),
            HttpResponse(b'<html lang="en"><p id="main">Welcome</p><a href="/">Deutsch</a><a href="#main">Skip</a><img src="pixel.png"></html>'),
        ]
        source = collect_source("https://own.example.invalid/")
        self.assertTrue(source_result(source))
        self.assertEqual([page["language"] for page in source["pages"]], ["de", "en"])
        self.assertEqual(source["pages"][1]["url"], "https://own.example.invalid/en")
        self.assertEqual(source["pages"][1]["links"][0]["url"], "https://own.example.invalid/")
        self.assertEqual(source["pages"][1]["links"][1]["url"], "https://own.example.invalid/en#main")
        self.assertEqual(source["pages"][1]["media"][0]["url"], "https://own.example.invalid/pixel.png")
        self.assertEqual(page_routes(source)["https://own.example.invalid/en"], "pages/page-2.html")
        self.assertEqual(self.connections[2].requests[0][2]["Cookie"], "locale=en")

    def test_missing_linked_pages_are_recorded_but_root_and_other_errors_still_fail(self):
        for status in [404, 410, 403, 503]:
            self.responses = [
                HttpResponse(b'<p>Start</p><a href="/missing">Defekt</a><a href="/contact">Kontakt</a>'),
                HttpResponse(status=status),
                HttpResponse(b"<p>Kontakt</p>"),
            ]
            with self.subTest(status=status):
                if status in {404, 410}:
                    source = collect_source("https://own.example.invalid/")
                    self.assertTrue(source_result(source))
                    self.assertEqual(len(source["pages"]), 2)
                    self.assertEqual(source["unavailable_pages"], [{"url": "https://own.example.invalid/missing", "status": status}])
                    self.assertEqual(source["pages"][0]["links"][0]["url"], "https://own.example.invalid/missing")
                else:
                    with self.assertRaises(SourceUnavailable):
                        collect_source("https://own.example.invalid/")
        self.responses = [HttpResponse(status=404)]
        with self.assertRaises(SourceUnavailable):
            collect_source("https://own.example.invalid/")
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_actual_crawl_preserves_owned_pages_aliases_and_external_links_without_fetching_them(self):
        root = (
            '<p>Eigener Start</p><a href="/kontakt#address">Kontakt</a><a href="/alias">Alternative</a>'
            '<a href="mailto:own@example.invalid">Mail</a><a href="https://foreign.example.invalid/">Extern</a>'
            '<a href="/image.png">Datei</a>'
        )
        contact = '<h2 id="address">Eigene Anschrift</h2>'
        self.responses = [HttpResponse(root.encode()), HttpResponse(contact.encode()), HttpResponse(contact.encode())]
        source = collect_source("https://own.example.invalid/")
        self.assertEqual(source["source_url"], "https://own.example.invalid/")
        self.assertEqual(len(source["pages"]), 2)
        self.assertEqual(source["pages"][1]["text"], ["Eigene Anschrift"])
        self.assertEqual(source["pages"][1]["anchors"], ["address"])
        self.assertEqual(set(source["pages"][1]["aliases"]), {"https://own.example.invalid/kontakt", "https://own.example.invalid/alias"})
        self.assertEqual(len(self.lookups), 3)
        self.assertTrue(all(host == "own.example.invalid" for host, _ in self.lookups))
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_crawl_rejects_linked_page_redirect_outside_original_origin(self):
        self.answers["foreign.example.invalid"] = [address("213.165.93.95")]
        self.responses = [
            HttpResponse(b'<p>Own root</p><a href="/contact">Contact</a>'),
            HttpResponse(status=302, headers={"Location": "https://foreign.example.invalid/contact"}),
            HttpResponse(b"<p>Own controlled foreign content</p>"),
        ]
        with self.assertRaisesRegex(SourceUnavailable, "verlässt die freigegebene Website"):
            collect_source("https://own.example.invalid/")
        self.assertEqual(len(self.connections), 3)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_source_document_decodes_declared_or_meta_charset_and_rejects_unreadable_content(self):
        for content, mime in [
            ("<p>Café</p>".encode("latin-1"), "text/html; charset=iso-8859-1"),
            ('<meta charset="utf-8"><p>Café</p>'.encode(), "text/html"),
        ]:
            self.responses = [HttpResponse(content, headers={"Content-Type": mime})]
            with self.subTest(mime=mime):
                self.assertIn("Café", source_document("https://own.example.invalid/")["text"])
        for content, mime in [
            (b"{}", "application/json"),
            (b"<title>Own title only</title>", "text/html"),
            (b"\xff", "text/html"),
            (b"<p>Own</p>", "text/html; charset=own-nonexistent-encoding"),
        ]:
            self.responses = [HttpResponse(content, headers={"Content-Type": mime})]
            with self.subTest(mime=mime, size=len(content)), self.assertRaises(SourceUnavailable):
                source_document("https://own.example.invalid/")

    def test_crawl_page_limit_accepts_boundary_and_rejects_overflow_without_partial_success(self):
        for count in [maximum_source_pages - 1, maximum_source_pages, maximum_source_pages + 1]:
            self.responses = [
                HttpResponse((f"<p>Eigene Seite {index}</p>" + (f'<a href="/page-{index + 1}">Weiter</a>' if index < count - 1 else "")).encode())
                for index in range(count)
            ]
            before = len(self.connections)
            with self.subTest(pages=count):
                if count > maximum_source_pages:
                    with self.assertRaises(SourceUnavailable):
                        collect_source("http://own.example.invalid/")
                    self.assertEqual(len(self.connections) - before, maximum_source_pages)
                else:
                    self.assertEqual(len(collect_source("http://own.example.invalid/")["pages"]), count)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_crawl_total_snapshot_limit_fails_before_returning_a_truncated_page_set(self):
        self.responses = [
            HttpResponse((f"<p>Eigene Seite {index} " + "x" * 500000 + f'</p><a href="/page-{index + 1}">Weiter</a>').encode()) for index in range(75)
        ]
        with self.assertRaisesRegex(SourceUnavailable, "Inhalte sind zu umfangreich"):
            collect_source("http://own.example.invalid/")
        self.assertLess(len(self.connections), 75)
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_crawl_keeps_non_html_resource_links_without_reading_their_bodies(self):
        self.responses = [
            HttpResponse(b'<p>Start</p><a href="/image.asp?id=1">Bild</a><a href="/contact">Kontakt</a>'),
            HttpResponse(headers={"Content-Type": "image/jpeg"}, failure=OSError("Binary body must not be read")),
            HttpResponse(b"<p>Kontakt</p>"),
        ]
        source = collect_source("https://own.example.invalid/")
        self.assertEqual(len(source["pages"]), 2)
        self.assertEqual(source["pages"][0]["links"][0]["url"], "https://own.example.invalid/image.asp?id=1")
        self.responses = [HttpResponse(headers={"Content-Type": "application/pdf"})]
        with self.assertRaises(SourceUnavailable):
            collect_source("https://own.example.invalid/")
        self.assertTrue(all(connection.closed for connection in self.connections))
