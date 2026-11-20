import json
from copy import deepcopy
from unittest import TestCase

from app.presentation_panorama_reference import panorama_presentation_reference
from app.source_panorama_bindings import panorama_binding_files
from app.test_cases.panorama_function_fixtures import panorama_function_fixture


def information_fixture():
    review, _, page, _, _ = panorama_function_fixture()
    tour = deepcopy(page["capabilities"][0]["source"])
    card, logo = "https://own-source.example.invalid/contact.png", "https://own-source.example.invalid/logo.png"
    tour["skin_images"] = [
        {"url": card, "label": "Navi-Kontakt", "informative": True},
        {"url": logo, "label": "Originalhersteller", "informative": True},
    ]
    library = [{**entry, "path": f"assets/panorama-{index}.webp", "width": 100, "height": 100} for index, entry in enumerate(review["media_library"])]
    for index, (url, kind, texts) in enumerate(
        [(card, "TEXT_GRAPHIC", ["Originalfirma", "Tel. 0123"]), (logo, "VISUAL_CONTENT", ["ORIGINAL.EXAMPLE"])]
    ):
        library.append(
            {
                "url": url,
                "path": f"assets/information-{index}.png",
                "width": 118,
                "height": 47,
                "sha256": str(index + 2) * 64,
                "source_information": {"source_sha256": str(index) * 64, "kind": kind, "texts": texts, "uncertain": False},
            }
        )
    source = {"pages": [{"url": "https://own-source.example.invalid/", "title": "Original", "links": [], "panoramas": [tour]}]}
    return source, library


def module_data(module):
    chunks = module.split("const data = [\n", 1)[1].split('].join("");', 1)[0].strip().removesuffix(",")
    return json.loads("".join(json.loads("[" + chunks + "]")))


class PanoramaInformationCases(TestCase):
    def test_information_review_receives_its_bound_original_texts_and_images_without_mistaking_it_for_the_room_view(self):
        source, library = information_fixture()
        files, bindings = panorama_binding_files(source, library)
        review = {
            "source": source,
            "media_library": library,
            "panorama_bindings": bindings,
            "response": {"files": [{"path": path} for path in files]},
        }
        page = {"source_page": 0, "path": "index.html"}
        view = panorama_presentation_reference(review, page, "index.html")
        self.assertEqual(view["kind"], "PANORAMA_VIEW")
        self.assertEqual(view["tours"][0]["menu_order"], source["pages"][0]["panoramas"][0]["navigation"])
        self.assertEqual(view["tours"][0]["scene_order"][0]["url"], source["pages"][0]["panoramas"][0]["scenes"][0]["url"])
        self.assertIsNone(panorama_presentation_reference(review, page, "unrelated.html"))
        reference = panorama_presentation_reference(review, page, bindings[0]["path"])
        self.assertEqual(reference["kind"], "PANORAMA_INFORMATION")
        self.assertEqual(reference["information"]["texts"], ["Originalfirma", "Tel. 0123", "ORIGINAL.EXAMPLE"])
        self.assertEqual(reference["information"]["images"][0]["path"], "assets/information-1.png")
        changed = deepcopy(review)
        changed["media_library"][-1]["source_information"]["texts"] = ["Unbelegte andere Firma"]
        with self.assertRaisesRegex(ValueError, "Original- und Medienzuordnung"):
            panorama_presentation_reference(changed, page, bindings[0]["path"])

    def test_prepared_tour_owns_its_complete_contact_and_authentic_graphic_data_for_automatic_native_display(self):
        source, library = information_fixture()
        files, bindings = panorama_binding_files(source, library)
        module = files[bindings[0]["module"]]
        data = module_data(module)
        self.assertEqual(data["information_label"], "Kontakt")
        self.assertEqual(data["texts"], ["Originalfirma", "Tel. 0123", "ORIGINAL.EXAMPLE"])
        self.assertEqual(data["images"], [{"label": "Originalhersteller", "path": "assets/information-1.png", "width": 118, "height": 47}])
        self.assertIn("information: { label: original.information_label, texts: informationTexts,", module)
        self.assertIn("images: informationImages, links: original.links", module)
        self.assertEqual(data["links"], [])
        self.assertNotIn("assets/information-0.png", module)
        self.assertEqual(panorama_binding_files(source, library), (files, bindings))

    def test_missing_uncertain_or_unmeasured_original_information_cannot_be_prepared_as_an_optional_empty_panel(self):
        source, library = information_fixture()
        for change in ["missing", "uncertain", "dimensions"]:
            values = deepcopy(library)
            if change == "missing":
                values.pop()
            elif change == "uncertain":
                values[-1]["source_information"]["uncertain"] = True
            else:
                values[-1]["width"] = None
            with self.subTest(change=change), self.assertRaises(ValueError):
                panorama_binding_files(source, values)
