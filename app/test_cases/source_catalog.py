import hashlib
import time
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.job_build_progress import step_counts
from app.source_catalog_capture import collect_catalog
from app.source_catalog_contract import catalog_states_valid, missing_catalog_states
from app.source_function_inventory import source_function_inventory
from app.source_http import SourceUnavailable, fetch_public
from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.test_cases.http_fixtures import HttpCase, HttpResponse, address
from app.test_cases.source_fixtures import source_page

original = (
    '<base href="https://own-source.example.invalid/cms/"><p>Anwendungsfälle</p>'
    "<a href=\"javascript:anw(31,'de')\">Auftauen</a><a href=\"javascript:anw(41,'de')\">Auf Anfrage</a>"
    '<script src="catalog.js"></script>'
)
script = "function ownCatalog() { return 'own readonly contract fixture'; }"
script_sha256 = hashlib.sha256(script.encode()).hexdigest()
response = b'<h3><a href="../product">Originalprodukt</a></h3><p>Originalbeschreibung</p><img src="original.jpg">'


class SourceCatalogCases(TestCase):
    def setUp(self):
        self.enterContext(patch("app.source_catalog_capture.catalog_script_sha256", script_sha256))
        self.enterContext(patch("app.source_catalog_contract.catalog_script_sha256", script_sha256))

    def collect(self, page, cache=None):
        page["scripts"][0].update(text=None, shared=True)
        scripts = {page["scripts"][0]["url"]: {"text": script}}
        with (
            patch("app.source_catalog_capture.catalog_script_sha256", script_sha256),
            patch("app.source_catalog_contract.catalog_script_sha256", script_sha256),
            patch("app.source_catalog_capture.fetch_public", side_effect=lambda url, **options: (url, "text/html; charset=utf-8", response)),
        ):
            collect_catalog(page, time.monotonic() + 30, scripts, {} if cache is None else cache)
            self.assertTrue(catalog_states_valid(page))
            self.assertTrue(source_function_inventory({"pages": [page]})["capture_complete"])
        return page

    def test_catalog_capture_preserves_product_assignments_original_hashes_and_conditional_media(self):
        page = self.collect(source_page(original))
        states = page["catalog_states"]
        self.assertEqual([state["category"] for state in states], [31, 41])
        self.assertEqual([state["label"] for state in states], ["Auftauen", "Auf Anfrage"])
        self.assertEqual(states[0]["text"], ["Originalprodukt", "Originalbeschreibung"])
        self.assertEqual(states[0]["links"][0]["url"], "https://own-source.example.invalid/product")
        self.assertEqual(states[0]["response_sha256"], hashlib.sha256(response).hexdigest())
        self.assertEqual(
            page["media"], [{"url": "https://own-source.example.invalid/cms/original.jpg", "kind": "img", "alt": "", "initially_hidden": True}]
        )
        self.assertNotIn("Originalbeschreibung", page["text"])
        frozen = deepcopy(page)
        self.assertEqual(missing_catalog_states({"pages": [page]}), [])
        self.assertEqual(page, frozen)
        self.assertEqual(step_counts({"source": {"pages": [page]}})["original_functions"], (2, 2, "Produktzuordnungen gesichert"))

    def test_uncaptured_catalog_states_block_initial_generation_instead_of_claiming_complete_originals(self):
        page = source_page(original)
        source = {"pages": [page]}
        self.assertEqual(len(missing_catalog_states(source)), 2)
        self.assertFalse(source_function_inventory(source)["capture_complete"])
        with self.assertRaisesRegex(SourceFunctionUnavailable, "2 nachgeladene Originalzustände.*Auftauen"):
            check_source_functions(source)

    def test_unknown_catalog_code_and_foreign_base_never_trigger_a_remote_content_request(self):
        for change in ["script", "base"]:
            page = source_page(original)
            page["scripts"][0]["text"] = script
            if change == "base":
                page["interactive_elements"][0]["attributes"]["href"] = "https://foreign.example.invalid/"
            digest = script_sha256 if change == "base" else "0" * 64
            with (
                patch("app.source_catalog_capture.catalog_script_sha256", digest),
                patch("app.source_catalog_capture.fetch_public") as fetch,
                self.assertRaises(SourceUnavailable),
            ):
                collect_catalog(page, time.monotonic() + 30, {}, {})
            fetch.assert_not_called()

    def test_changed_catalog_trigger_language_or_missing_response_invalidates_the_capture(self):
        page = self.collect(source_page(original))
        for key, value in [
            ("language", "en"),
            ("response_sha256", "wrong"),
            ("script_sha256", "0" * 64),
            ("bytes", True),
            ("control", None),
            ("url", "https://foreign.example.invalid/anwendungen-produkte.asp"),
            ("url", "https://[invalid/anwendungen-produkte.asp"),
        ]:
            changed = deepcopy(page)
            changed["catalog_states"][0][key] = value
            with self.subTest(key=key), patch("app.source_catalog_contract.catalog_script_sha256", script_sha256):
                self.assertFalse(catalog_states_valid(changed))
                self.assertEqual(len(missing_catalog_states({"pages": [changed]})), 2)
                self.assertFalse(source_function_inventory({"pages": [changed]})["capture_complete"])

    def test_nested_original_catalog_functions_block_instead_of_disappearing_from_the_capture(self):
        page = source_page(original)
        page["scripts"][0]["text"] = script
        for body in [b'<button onclick="unknown()">Aktion</button>', b'<a href="javascript:unknown()">Weiter</a>']:
            with (
                patch(
                    "app.source_catalog_capture.fetch_public",
                    return_value=("https://own-source.example.invalid/cms/anwendungen-produkte.asp", "text/html", body),
                ),
                self.assertRaisesRegex(SourceUnavailable, "ungeklärte Originalfunktionen"),
            ):
                collect_catalog(page, time.monotonic() + 30, {}, {})
            self.assertNotIn("catalog_states", page)


class SourceCatalogTransportCases(HttpCase):
    def test_catalog_transport_sends_only_the_bound_original_read_request(self):
        self.responses = [HttpResponse(b"<p>Originalprodukt</p>")]
        body = b'<msg kat_id="31" lang="de"/>'
        self.assertEqual(fetch_public("https://own.example.invalid/cms/anwendungen-produkte.asp", catalog_request=body)[2], b"<p>Originalprodukt</p>")
        connection = self.connections[0]
        self.assertEqual(connection.requests[0][:2], ("POST", "/cms/anwendungen-produkte.asp"))
        self.assertEqual(connection.bodies, [body])
        self.assertTrue(connection.closed)

    def test_catalog_transport_rejects_other_posts_redirects_and_private_targets(self):
        for url, body in [
            ("https://own.example.invalid/submit", b'<msg kat_id="31" lang="de"/>'),
            ("https://own.example.invalid/cms/anwendungen-produkte.asp", b'<msg action="delete"/>'),
        ]:
            self.responses = [HttpResponse()]
            with self.subTest(url=url), self.assertRaises(SourceUnavailable):
                fetch_public(url, catalog_request=body)
            self.assertFalse(self.connections[-1].requests)
        self.responses = [HttpResponse(status=302, headers={"Location": "/other"})]
        with self.assertRaisesRegex(SourceUnavailable, "weitergeleitet"):
            fetch_public("https://own.example.invalid/anwendungen-produkte.asp", catalog_request=b'<msg kat_id="31" lang="de"/>')
        self.answers["private.example.invalid"] = [address("127.0.0.1")]
        before = len(self.connections)
        with self.assertRaises(SourceUnavailable):
            fetch_public("https://private.example.invalid/anwendungen-produkte.asp", catalog_request=b'<msg kat_id="31" lang="de"/>')
        self.assertEqual(len(self.connections), before)
