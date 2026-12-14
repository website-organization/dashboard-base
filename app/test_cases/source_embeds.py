from types import SimpleNamespace

from app.source_crawl import collect_source
from app.source_embeds import embedded_document_addresses
from app.source_function_inventory import source_function_inventory
from app.source_page_capture import discover_page_goals
from app.test_cases.http_fixtures import HttpCase, HttpResponse
from app.test_cases.source_fixtures import source_page


class SourceEmbedCases(HttpCase):
    def test_legacy_frames_discover_their_documents_and_menu_links(self):
        root = (
            '<frameset rows="267,*"><frame name="Banner" src="seite/top.htm">'
            '<frameset cols="205,*"><frame name="Inhalt" src="seite/menue.htm">'
            '<frame name="Hauptframe" src="seite/inhalt.htm">'
            '<frame src="https://foreign.example.invalid/ignored"></frameset></frameset>'
        )
        menu = '<a href="angebot.htm" target="Hauptframe">Angebot</a><a href="../">Start</a>'
        self.responses = [
            HttpResponse(root.encode()),
            HttpResponse(b"<h1>Obsthof</h1>"),
            HttpResponse(menu.encode()),
            HttpResponse(b"<p>Ferienwohnung</p>"),
            HttpResponse(b"<p>Details des Angebots</p>"),
        ]
        source = collect_source("https://own.example.invalid/")
        self.assertEqual(
            [page["url"] for page in source["pages"]],
            ["https://own.example.invalid/" + path for path in ("", "seite/top.htm", "seite/menue.htm", "seite/inhalt.htm", "seite/angebot.htm")],
        )
        frames = source["pages"][0]["interactive_elements"]
        self.assertTrue(all(frame["tag"] == "frame" and frame["parent"] is None for frame in frames))
        inventory = source_function_inventory(source)
        self.assertTrue(inventory["capture_complete"])
        self.assertTrue(all(entry["source"]["embedded_path"] for entry in inventory["pages"][0]["capabilities"][:3]))
        self.assertEqual(len(self.lookups), 5)
        self.assertTrue(all(host == "own.example.invalid" for host, _ in self.lookups))
        added = []
        coordinator = SimpleNamespace(
            goals={"root": {"url": source["source_url"]}},
            discovery_source=lambda: {**source, "pages": source["pages"][:1]},
            add=added.append,
        )
        discover_page_goals(coordinator)
        self.assertEqual(added, ["https://own.example.invalid/seite/" + name for name in ("top.htm", "menue.htm", "inhalt.htm")])

    def test_nested_same_origin_frames_are_collected_once_with_original_base_and_cycles_without_foreign_requests(self):
        root = (
            '<base href="https://own.example.invalid/embed/"><p>Start</p><iframe src="first.html"></iframe>'
            '<iframe src="https://foreign.example.invalid/untrusted"></iframe><object data="second.html"></object>'
        )
        first = '<p>Eigene eingebettete Information</p><iframe src="second.html"></iframe><iframe src="../#start"></iframe>'
        self.responses = [HttpResponse(root.encode()), HttpResponse(first.encode()), HttpResponse(b"<p>Zweite eingebettete Information</p>")]
        source = collect_source("https://own.example.invalid/")
        self.assertEqual(
            [page["url"] for page in source["pages"]],
            ["https://own.example.invalid/", "https://own.example.invalid/embed/first.html", "https://own.example.invalid/embed/second.html"],
        )
        inventory = source_function_inventory(source)
        self.assertTrue(inventory["capture_complete"])
        self.assertEqual(inventory["missing_embedded_documents"], [])
        self.assertEqual(inventory["pages"][0]["capabilities"][0]["source"]["embedded_path"], "pages/page-2.html")
        self.assertEqual(len(self.lookups), 3)
        self.assertTrue(all(host == "own.example.invalid" for host, _ in self.lookups))
        self.assertTrue(all(connection.closed for connection in self.connections))

    def test_unread_frames_invalidate_capture_completeness_without_discarding_their_capabilities(self):
        page = source_page('<p>Start</p><iframe src="/gallery.html"></iframe>', "https://own.example.invalid/")
        source = {"pages": [page]}
        inventory = source_function_inventory(source)
        self.assertFalse(inventory["capture_complete"])
        self.assertEqual(inventory["missing_embedded_documents"], [{"source_page": 0, "url": "https://own.example.invalid/gallery.html"}])
        self.assertEqual(inventory["pages"][0]["capabilities"][0]["source"]["tag"], "iframe")
        source["pages"].append(source_page("<p>Galerieinhalt</p>", "https://own.example.invalid/gallery.html"))
        self.assertTrue(source_function_inventory(source)["capture_complete"])

    def test_embedded_addresses_reject_credentials_invalid_ports_control_characters_and_foreign_origins(self):
        page = {
            "url": "https://own.example.invalid/",
            "interactive_elements": [
                {"tag": "iframe", "attributes": {"src": value}}
                for value in [
                    "https://user:password@own.example.invalid/frame.html",
                    "https://own.example.invalid:65536/frame.html",
                    "https://own.example.invalid/\nframe.html",
                    "https://foreign.example.invalid/frame.html",
                    "http://own.example.invalid/frame.html",
                    "data:text/html,untrusted",
                    "/frame.html#part",
                    "https://own.example.invalid/frame.html",
                ]
            ],
        }
        self.assertEqual(embedded_document_addresses(page), ["https://own.example.invalid/frame.html"])
