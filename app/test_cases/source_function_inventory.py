from copy import deepcopy
from unittest import TestCase

from app.probe_protocol import source_result
from app.source_function_inventory import source_function_inventory
from app.test_cases.source_fixtures import source_page


class SourceFunctionInventoryCases(TestCase):
    def test_javascript_links_require_independent_cases_even_when_their_script_is_shared(self):
        first = source_page('<script src="catalog.js"></script><a href="javascript:anw(29,\'de\')">Alarmgeräte</a>')
        first["scripts"][0].update(text="function anw(id,lang) { loadProducts(id,lang); }", external=False)
        second = source_page(
            '<script src="catalog.js"></script><a href="JaVaScRiPt:anw(29,\'en\')">Alarm devices</a><a href="products.html">Products</a>',
            "https://own-source.example.invalid/english",
        )
        second["scripts"][0].update(text=None, external=False, shared=True)
        source = {"pages": [first, second]}
        original = deepcopy(source)
        inventory = source_function_inventory(source)
        for page in inventory["pages"]:
            capabilities = page["capabilities"]
            self.assertEqual([entry["kind"] for entry in capabilities], ["CONTROL", "SCRIPT"])
            self.assertIn("anw(29,", capabilities[0]["source"]["attributes"]["href"])
            self.assertEqual(capabilities[0]["source"]["tag"], "a")
        self.assertEqual(source, original)

    def test_original_lightbox_and_download_links_keep_their_targets_and_require_real_function_cases(self):
        page = source_page(
            '<base href="https://own-source.example.invalid/assets/">'
            '<a href="network.jpg" rel="lightbox[network]" aria-label="Vergrößern">Bild</a>'
            '<a href="instructions.pdf" download="Anleitung.pdf" target="_blank" rel="noopener">Anleitung</a>'
            '<a href="ordinary.PDF?language=de">Weitere Anleitung</a>'
            '<a href="../contact">Kontakt</a>'
        )
        source = {"pages": [page]}
        inventory = source_function_inventory(source)
        capabilities = inventory["pages"][0]["capabilities"]
        self.assertTrue(inventory["capture_complete"])
        self.assertEqual(len(capabilities), 3)
        self.assertEqual([entry["kind"] for entry in capabilities], ["CONTROL", "CONTROL", "CONTROL"])
        first, second, third = [entry["source"]["attributes"] for entry in capabilities]
        self.assertEqual(first["href"], "https://own-source.example.invalid/assets/network.jpg")
        self.assertEqual(first["aria-label"], "Vergrößern")
        self.assertEqual(first["rel"], "lightbox[network]")
        self.assertEqual(second["href"], "https://own-source.example.invalid/assets/instructions.pdf")
        self.assertEqual(second["download"], "Anleitung.pdf")
        self.assertEqual(second["target"], "_blank")
        self.assertEqual(third["href"], "https://own-source.example.invalid/assets/ordinary.PDF?language=de")
        page["behavior_version"] = 2
        self.assertFalse(source_function_inventory(source)["capture_complete"])

    def test_inventory_includes_forms_owned_controls_native_media_roles_handlers_and_resolved_shared_scripts(self):
        first = source_page(
            '<form id="contact"><input name="email"><button>Send</button></form><input form="contact" name="extra">'
            '<input id="range" type="range"><button id="calculate" onclick="calculate()">Berechnen</button>'
            '<details id="details"><summary>Mehr</summary>Inhalt</details><div role="tab">Auswahl</div>'
            '<video controls src="movie.mp4"></video><canvas id="chart"></canvas><script src="library.js"></script>'
        )
        first["scripts"][0].update(text="function ownFunction() { return 3; }", external=False)
        second = source_page('<script src="library.js"></script>', "https://own-source.example.invalid/second")
        second["scripts"][0].update(text=None, external=False, shared=True)
        source = {"pages": [first, second]}
        original = deepcopy(source)
        inventory = source_function_inventory(source)
        self.assertTrue(inventory["capture_complete"])
        capabilities = inventory["pages"][0]["capabilities"]
        self.assertEqual([entry["kind"] for entry in capabilities], ["FORM", *["CONTROL"] * 6, "SCRIPT"])
        self.assertEqual(
            [entry["source"]["tag"] for entry in capabilities if entry["kind"] == "CONTROL"], ["input", "button", "details", "div", "video", "canvas"]
        )
        self.assertEqual(capabilities[-1]["source"], inventory["pages"][1]["capabilities"][-1]["source"])
        self.assertEqual(inventory["pages"][1]["path"], "pages/page-2.html")
        self.assertEqual(source, original)
        first["text"].append("Neue wichtige Information")
        self.assertNotEqual(source_function_inventory(source)["source_sha256"], inventory["source_sha256"])
        first.pop("behavior_version")
        self.assertFalse(source_function_inventory(source)["capture_complete"])

    def test_inventory_rejects_cyclic_parentage_instead_of_silently_omitting_a_control(self):
        page = source_page('<input name="own">')
        page["interactive_elements"][0]["parent"] = 0
        with self.assertRaises(ValueError):
            source_function_inventory({"pages": [page]})

    def test_source_capture_version_requires_exact_supported_integer_without_reclassifying_legacy_data(self):
        page = {**source_page('<p>Eigene Informationen</p><iframe src="https://own-frame.example.invalid/"></iframe>'), "aliases": []}
        source = {"source_url": page["url"], "pages": [page]}
        self.assertTrue(source_result(source))
        self.assertTrue(source_function_inventory(source)["capture_complete"])
        self.assertEqual(source_function_inventory(source)["pages"][0]["capabilities"][0]["source"]["tag"], "iframe")
        for version in [True, "3", 1, 2, 4]:
            page["behavior_version"] = version
            with self.subTest(version=version):
                self.assertFalse(source_result(source))
        page.pop("behavior_version")
        self.assertTrue(source_result(source))
        self.assertFalse(source_function_inventory(source)["capture_complete"])
