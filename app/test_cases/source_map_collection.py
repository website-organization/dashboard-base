import copy
from unittest import TestCase

from app.source_map_collection import map_collection_data
from app.source_map_markup import map_content_text, map_markup


class SourceMapCollectionCases(TestCase):
    def original(self):
        background = {
            "name": "OpenStreetMap",
            "url_template": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            "maxZoom": 19,
            "attribution": "© [[https://www.openstreetmap.org/copyright|OpenStreetMap]]",
        }
        feature = {
            "id": "own-agency",
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [12, 50]},
            "properties": {
                "name": "<b>Own agency</b><br>Own country",
                "description": "Own address\n[[www.own.example.invalid]]",
                "extent": [11, 49, 13, 51],
            },
        }
        return {
            "url": "https://umap.openstreetmap.fr/de/map/own_12345",
            "configuration": {
                "geometry": {"type": "Point", "coordinates": [12, 50]},
                "properties": {"id": 12345, "name": "Own locations", "tilelayers": [background], "zoom": 3},
            },
            "layers": [{"data": {"features": [feature]}}],
        }

    def test_collection_preserves_every_original_location_property_and_documents_bare_host_and_background_replacements(self):
        value = self.original()
        before = copy.deepcopy(value)
        data, evidence = map_collection_data(value, [], "de")
        self.assertEqual(value, before)
        point = data["locations"][0]
        self.assertEqual((point["name"], point["latitude"], point["longitude"]), ("Own agency Own country", 50, 12))
        self.assertEqual(point["original"], value["layers"][0]["data"]["features"][0])
        self.assertIn("Own address", map_content_text(point["content"]))
        self.assertTrue(any(entry["kind"] == "BARE_HOST_LINK" for entry in evidence["changes"]))
        self.assertFalse(evidence["complete_function_approval"])
        self.assertEqual(data["backgrounds"][0]["template"], "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
        value["configuration"]["properties"]["tilelayers"].append(
            {
                "name": "German style",
                "url_template": "https://{s}.tile.openstreetmap.de/tiles/osmde/{z}/{x}/{y}.png",
                "minZoom": 2,
                "maxZoom": 17,
                "attribution": "Original provider",
            }
        )
        updated, changed = map_collection_data(value, [], "de")
        self.assertEqual(updated["backgrounds"][1]["template"], "https://{s}.tile.openstreetmap.de/{z}/{x}/{y}.png")
        self.assertEqual((updated["backgrounds"][1]["minimumZoom"], updated["backgrounds"][1]["maximumZoom"]), (2, 17))
        self.assertTrue(any(entry["kind"] == "BACKGROUND_ADDRESS_UPDATE" for entry in changed["changes"]))
        value["layers"][0]["data"].update(_umap_options={"color": "OrangeRed"})
        value["layers"][0]["data"]["features"][0]["properties"].update(_umap_options={"color": None})
        self.assertEqual(map_collection_data(value, [], "de")[0]["locations"][0]["color"], "OrangeRed")

    def test_popup_markup_keeps_text_contacts_original_images_and_formatting_without_executing_source_html(self):
        url = "https://own.example.invalid/photo.png"
        media = {url: {"path": "assets/original-photo.png", "width": 320, "height": 200}}
        nodes, changes = map_markup("# **Own heading**\nOwn address\n{{" + url + "}}\n[[mailto:own@example.invalid|Own email]]", url, media)
        self.assertIn("Own heading", map_content_text(nodes))
        self.assertIn("Own address", map_content_text(nodes))
        self.assertIn("Own email", map_content_text(nodes))
        image = next(entry for entry in nodes if entry["kind"] == "image")
        self.assertEqual((image["url"], image["width"], image["height"]), ("assets/original-photo.png", 320, 200))
        self.assertEqual(changes, [])
        titled, _ = map_markup('<a href="https://own.example.invalid/" title="Original title">Own link</a>', url, media)
        self.assertEqual(titled[0]["title"], "Original title")
        with self.assertRaises(ValueError):
            map_markup("{large}" * 100, url, media, {"large": "x" * 2000})
        for unsafe in [
            "<script>Own script</script>",
            '<b onclick="own()">Own text</b>',
            "{{{https://own.example.invalid/frame}}}",
            "[[javascript:own()|Own action]]",
            "{{https://own.example.invalid/missing.png}}",
        ]:
            with self.subTest(source=unsafe), self.assertRaises(ValueError):
                map_markup(unsafe, url, media)

    def test_unknown_location_information_and_geometry_or_custom_popup_never_silently_become_a_complete_replacement(self):
        for parameter in ["access-token", "access_token", "api%5Fkey", "subscription-key"]:
            original = self.original()
            background = {"name": "Own keyed background", "url_template": "https://tiles.example.invalid/{z}/{x}/{y}.png?" + parameter + "=dummy"}
            original["configuration"]["properties"]["tilelayers"].append(background)
            with self.subTest(parameter=parameter):
                self.assertEqual(len(map_collection_data(original, [], "en")[0]["backgrounds"]), 1)
        for key, value in [("name", ""), ("minZoom", -1), ("maxZoom", True), ("tms", True)]:
            original = self.original()
            original["configuration"]["properties"]["tilelayers"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                map_collection_data(original, [], "en")
        for field, value in [
            ("geometry", {"type": "LineString", "coordinates": [[12, 50], [13, 51]]}),
            ("properties", {"name": "Own", "description": "Own", "additional_original_information": "Own fact"}),
            ("properties", {"name": "Own", "description": "Own", "_umap_options": {"popupContentTemplate": "{custom}"}}),
        ]:
            original = self.original()
            original["layers"][0]["data"]["features"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                map_collection_data(original, [], "en")
        with self.assertRaises(ValueError):
            map_collection_data(self.original(), [], "unsupported")

    def test_explicit_empty_popup_templates_are_documented_without_claiming_observed_original_functionality(self):
        value = self.original()
        value["configuration"]["properties"]["popupContentTemplate"] = ""
        value["layers"][0]["data"]["_umap_options"] = {"popupContentTemplate": ""}
        value["layers"][0]["data"]["features"][0]["properties"]["_umap_options"] = {"popupContentTemplate": ""}
        before = copy.deepcopy(value)
        data, evidence = map_collection_data(value, [], "de")
        changes = [entry for entry in evidence["changes"] if entry["kind"] == "EMPTY_POPUP_TEMPLATE_REPLACED"]
        self.assertEqual(len(changes), 3)
        self.assertEqual(changes[0]["source_path"], ["configuration", "properties", "popupContentTemplate"])
        self.assertTrue(all(entry["original_runtime"] == "UNVERIFIED_CONFIGURATION_ONLY" for entry in changes))
        self.assertIn("Own address", map_content_text(data["locations"][0]["content"]))
        self.assertEqual(value, before)
        self.assertFalse(evidence["complete_function_approval"])
