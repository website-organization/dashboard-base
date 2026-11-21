import copy
import json
from unittest import TestCase

from app.source_interaction_bindings import interaction_binding_files
from app.source_navigation_data import source_navigation_data
from app.source_slider_data import source_slider_data
from app.source_slider_observations import slider_observation_policy, slider_script_sha256


def original_element(tag, parent=None, text="", **attributes):
    return {"tag": tag, "parent": parent, "text": text, "attributes": attributes}


def original_asset(path):
    return {"path": path, "width": 32, "height": 20, "sha256": "a" * 64}


def navigation_fixture():
    data = {
        "dataid": "menu",
        "baseurl": "",
        "lang": "de",
        "e1": 1,
        "home_id": 1,
        "idx": {name: index for index, name in enumerate(["pid", "id", "n", "href", "tgt", "ik", "cls", "smap"])},
        "data": [[-1, 0, "Root", "de"], [0, 1, "Start", "de"], [1, 2, "Details", "de?x=1&amp;y=2"]],
    }
    page = {
        "url": "https://example.com/cms/de",
        "language": "de",
        "links": [],
        "scripts": [{"text": "Cms4d.Nav.Data.AddDOM(" + json.dumps(data) + ");"}],
        "interactive_elements": [
            original_element("base", href="https://example.com/cms/"),
            original_element("div", **{"class": "cms4d_fmenu_container", "data-dataid": "menu"}),
            original_element("div", **{"class": "langmenu"}),
            original_element("a", 2, "Deutsch", href="de"),
            original_element("img", 3, src="de.png"),
            original_element("a", 2, "English", href="en"),
            original_element("img", 5, src="en.png"),
        ],
    }
    source = {"pages": [page, {"url": "https://example.com/cms/en", "language": "en"}, {"url": page["url"] + "?x=1&y=2"}]}
    library = {"https://example.com/cms/" + language + ".png": original_asset("media/" + language + ".png") for language in ["de", "en"]}
    return source, library


def slider_fixture():
    page = {
        "url": "https://example.com/cms/de",
        "interactive_elements": [
            original_element("div", **{"class": "cms4d_slider3", "data-params": "{autoplay:1,wait_ms:4000,scursor:1}"}),
            original_element("div", 0, **{"class": "slide"}),
            original_element("img", 1, src="a.png", alt="Produkt A"),
            original_element("div", 0, **{"class": "slide"}),
            original_element("img", 3, src="b.png", alt="Produkt B"),
        ],
    }
    states = [
        {"slider": 0, "slide": index, "total": 2, "media": [{"url": "https://example.com/cms/" + name + ".png"}]} for index, name in enumerate("ab")
    ]
    observations = [{"policy": slider_observation_policy, "script_sha256": slider_script_sha256, "states": copy.deepcopy(states)} for _ in range(2)]
    library = {"https://example.com/cms/" + name + ".png": original_asset("media/" + name + ".png") for name in "ab"}
    return {"pages": [page]}, observations, library


class NativeInteractionFidelityCases(TestCase):
    def test_language_fallback_targets_are_relative_to_the_own_nested_page_without_changing_shared_module_bytes(self):
        source, library = navigation_fixture()
        own_page = copy.deepcopy(source["pages"][0])
        own_page.update(url=source["pages"][1]["url"], language="en")
        source["pages"][1] = own_page
        source["pages"][2].update(interactive_elements=[], scripts=[])
        review = {"source": source, "media_library": [{**asset, "url": url} for url, asset in library.items()]}
        files, bindings = interaction_binding_files(review, {})
        self.assertEqual(bindings[0]["language_targets"], {"de": "index.html", "en": "pages/page-2.html"})
        self.assertEqual(bindings[1]["language_targets"], {"de": "../index.html", "en": "page-2.html"})
        self.assertEqual(bindings[0]["module"], bindings[1]["module"])
        self.assertEqual(len(files), 1)

    def test_navigation_keeps_original_hierarchy_document_base_entities_and_contextual_language_targets(self):
        source, library = navigation_fixture()
        result = source_navigation_data(source, 0, library)
        home = result["definition"]["entries"][0]
        self.assertEqual(home["href"], "index.html")
        self.assertEqual(home["children"][0]["href"], "pages/page-3.html")
        self.assertEqual([entry["href"] for entry in result["definition"]["languages"]], ["index.html", "pages/page-2.html"])
        self.assertEqual({entry["path"] for entry in result["media"]}, {"media/de.png", "media/en.png"})

    def test_navigation_rejects_missing_original_destinations_images_or_ambiguous_initializer(self):
        for failure in ["destination", "image", "initializer"]:
            source, library = navigation_fixture()
            if failure == "destination":
                source["pages"].pop()
            elif failure == "image":
                library.pop("https://example.com/cms/en.png")
            else:
                source["pages"][0]["scripts"] *= 2
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                source_navigation_data(source, 0, library)

    def test_slider_keeps_each_original_state_image_alt_and_start_parameters(self):
        source, observations, library = slider_fixture()
        result = source_slider_data(source, 0, observations, library)
        definition = result[0]["definition"]
        self.assertEqual(definition["initialIndex"], 1)
        self.assertEqual(definition["autoplayMilliseconds"], 4000)
        self.assertEqual([slide["images"][0]["alt"] for slide in definition["slides"]], ["Produkt A", "Produkt B"])
        self.assertEqual([slide["images"][0]["src"] for slide in definition["slides"]], ["media/a.png", "media/b.png"])

    def test_slider_rejects_different_or_missing_states_images_foreign_evidence_and_unsupported_functions(self):
        for failure in ["different", "missing", "image", "evidence", "function"]:
            source, observations, library = slider_fixture()
            if failure == "different":
                observations[1]["states"][0]["media"][0]["url"] = "https://example.com/other.png"
            elif failure == "missing":
                for observation in observations:
                    observation["states"].pop()
            elif failure == "image":
                library.clear()
            elif failure == "evidence":
                observations[0]["script_sha256"] = "b" * 64
            else:
                source["pages"][0]["interactive_elements"].append(original_element("button", 1, "Extra function"))
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                source_slider_data(source, 0, observations, library)
