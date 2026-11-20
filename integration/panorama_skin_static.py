from copy import deepcopy
from unittest import TestCase

from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.source_panorama_bindings import panorama_binding_files
from app.source_panorama_hotspot_images import panorama_hotspot_images
from app.source_panorama_static import panorama_copyrights, prepared_panorama_copyrights, static_link_lines
from app.test_cases.panorama_function_fixtures import panorama_function_fixture
from integration.panorama_information import information_fixture, module_data


def hotspot_fixture():
    source, library = information_fixture()
    page = source["pages"][0]
    tour = page["panoramas"][0]
    tour["scenes"][0]["hotspots"] = [{"pan": 1, "tilt": 2, "scene": tour["initial"], "attributes": {"skinid": "Original Hotspot"}}]
    page["scripts"] = [
        {
            "url": page["url"] + "skin.js",
            "text": (
                "function SkinHotspotClass(skinObj,hotspot){this.__div.ggId='Original Hotspot';"
                "this._image.ggId='Original marker';image.src=basePath+'images/marker.png';"
                "me.player.openUrl(me.hotspot.url,me.hotspot.target);};this.addSkinHotspot=function(hotspot){};"
            ),
        }
    ]
    library.append(
        {
            "url": page["url"] + "images/marker.png",
            "path": "assets/original-marker.png",
            "sha256": "c" * 64,
            "width": 40,
            "height": 40,
            "quality": "NATIVE_SIZE",
        }
    )
    return source, library


class PanoramaSkinStaticCases(TestCase):
    def test_original_hotspot_image_role_is_bound_to_its_actual_script_scene_and_prepared_binary(self):
        source, library = hotspot_fixture()
        page, tour = source["pages"][0], source["pages"][0]["panoramas"][0]
        images = panorama_hotspot_images(source, page, tour, {entry["url"]: entry for entry in library})
        self.assertEqual(images["Original Hotspot"]["sha256"], "c" * 64)
        files, bindings = panorama_binding_files(source, library)
        self.assertIn(
            'new URL("../assets/original-marker.png", import.meta.url)', next(value for name, value in files.items() if name.endswith("scene-0.ts"))
        )
        review, plan, inventory_page, _, _ = panorama_function_fixture()
        inventory_page["capabilities"][0]["source"] = tour
        contract = source_function_tours({**review, "source": source, "media_library": library}, plan, inventory_page)[0]
        self.assertEqual(contract["scenes"][0]["hotspots"][0]["appearance"], {"sha256": "c" * 64, "width": 40, "height": 40})
        for change in ["unknown", "missing", "ambiguous", "action", "shared"]:
            changed, media = deepcopy(source), deepcopy(library)
            if change == "unknown":
                changed["pages"][0]["panoramas"][0]["scenes"][0]["hotspots"][0]["attributes"]["skinid"] = "Other"
            elif change == "missing":
                media.pop()
            elif change == "ambiguous":
                changed["pages"][0]["scripts"][0]["text"] = page["scripts"][0]["text"].replace(
                    "me.player.openUrl", "other.src=basePath+'other.png';me.player.openUrl"
                )
            elif change == "action":
                changed["pages"][0]["scripts"][0]["text"] = page["scripts"][0]["text"].replace("me.hotspot.url", "unrelated.url")
            else:
                changed["pages"].append({"url": page["url"] + "other", "scripts": [{**page["scripts"][0], "text": "different source"}]})
            with self.subTest(change=change), self.assertRaises(ValueError):
                panorama_binding_files(changed, media)
        changed = deepcopy(library)
        changed[-1]["sha256"] = "d" * 64
        self.assertNotEqual(panorama_binding_files(source, changed)[1], bindings)

    def test_static_information_contains_own_copyright_contact_and_provenance_without_script_or_fabricated_owner(self):
        source, library = information_fixture()
        source["pages"][0]["language"] = "de"
        catalogue = {
            "source_sha256": inventory_digest(source),
            "items": [
                {"id": "text-" + "a" * 64, "kind": "TEXT", "source": "©", "origins": [{"page": 0}]},
                {"id": "text-" + "b" * 64, "kind": "TEXT", "source": "© Foreign owner", "origins": [{"page": 1}]},
            ],
        }
        table = panorama_copyrights(source, catalogue)
        review = {"source": source, "original_catalogue": {"sha256": table["catalogue_sha256"]}, "panorama_static_information": table}
        self.assertEqual(prepared_panorama_copyrights(review, 0), [{"position": "text-" + "a" * 64, "text": "©"}])
        files, bindings = panorama_binding_files(source, library, table["pages"])
        data = module_data(files[bindings[0]["module"]])
        self.assertIn("©", data["texts"])
        html = files[bindings[0]["path"]]
        for text in ["Originalfirma", "Tel. 0123", "©"]:
            self.assertIn(text, html)
        self.assertNotIn("Foreign owner", html)
        self.assertNotIn("<script", html)
        self.assertIn('lang="de"', html)
        address = "https://maps.example/route?q=Rathenaustra%C3%9Fe+6&" + "&".join("parameter" + str(index) + "=value" for index in range(12))
        navigation = "\n".join(static_link_lines(address, "Original route"))
        self.assertIn('action="https://maps.example/route"', navigation)
        self.assertIn('method="get"', navigation)
        self.assertIn('value="Rathenaustraße 6"', navigation)
        self.assertEqual(navigation.count('type="hidden"'), 13)
        self.assertNotIn("<script", navigation)
        self.assertTrue(all(len(line) <= 150 for line in navigation.splitlines()))
        for address in ["https://maps.example/" + "x" * 99, "https://maps.example/" + "x" * 90 + "?a=12&b=12345678901234567890"]:
            self.assertTrue(all(len(line) <= 150 for line in static_link_lines(address, "Original route")))
        with self.assertRaises(ValueError):
            static_link_lines("https://maps.example/" + "x" * 200, "Unrepresentable original")
        for field in ["source_sha256", "catalogue_sha256"]:
            changed = deepcopy(review)
            changed["panorama_static_information"][field] = "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                prepared_panorama_copyrights(changed, 0)
