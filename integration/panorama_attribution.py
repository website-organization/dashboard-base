import base64
import hashlib
from copy import deepcopy
from unittest import TestCase

from app.source_function_tours import source_function_tours
from app.source_http import SourceUnavailable
from app.source_panorama_attribution import bound_panorama_player_information, panorama_player_information
from app.source_panorama_bindings import panorama_binding_files
from app.test_cases.panorama_function_fixtures import panorama_function_fixture
from integration.panorama_information import information_fixture, module_data


def about_script(markup):
    encoded = base64.b64encode(markup.encode()).decode()
    return 'function pano2vrPlayer(){};function originalAbout(){element.innerHTML=decodeOriginal("' + encoded + '");}'


def attributed_source():
    source, library = information_fixture()
    page = source["pages"][0]
    markup = '<div><p>Created with <a href="http://pano2vr.com/" target="_blank">Pano2VR</a></p></div>\';\n'
    page["scripts"] = [{"url": "https://own-source.example.invalid/player.js", "text": about_script(markup)}]
    return source, library, markup


class PanoramaAttributionCases(TestCase):
    def test_actual_encoded_paragraph_link_and_origin_hashes_are_preserved_without_stray_original_script_punctuation(self):
        source, library, markup = attributed_source()
        page = source["pages"][0]
        information = panorama_player_information(page)
        self.assertEqual(len(information), 1)
        self.assertEqual(information[0]["text"], "Created with Pano2VR")
        self.assertEqual(information[0]["links"], [{"text": "Pano2VR", "url": "http://pano2vr.com/"}])
        self.assertEqual(information[0]["script_text_sha256"], hashlib.sha256(page["scripts"][0]["text"].encode()).hexdigest())
        self.assertEqual(information[0]["decoded_markup_sha256"], hashlib.sha256(markup.encode()).hexdigest())
        self.assertEqual(information[0]["discarded_tail"], "';")
        files, bindings = panorama_binding_files(source, library)
        data = module_data(files[bindings[0]["module"]])
        self.assertEqual(data["player_information"], information)
        self.assertEqual(data["links"], information[0]["links"])
        self.assertEqual(data["texts"][-1], "Created with Pano2VR")
        self.assertEqual(data["provenance"], {"texts": ["Created with Pano2VR"], "links": information[0]["links"]})
        review, plan, inventory_page, _, _ = panorama_function_fixture()
        inventory_page["capabilities"][0]["source"] = page["panoramas"][0]
        contract = source_function_tours({**review, "source": source, "media_library": library}, plan, inventory_page)[0]
        self.assertEqual(contract["information"]["links"], information[0]["links"])
        self.assertIn("Created with Pano2VR", contract["information"]["texts"])
        self.assertEqual(contract["provenance"], data["provenance"])

    def test_shared_source_script_is_resolved_and_changed_or_fabricated_provenance_is_rejected(self):
        source, _, _ = attributed_source()
        page = source["pages"][0]
        information = panorama_player_information(page)
        shared = deepcopy(page)
        shared["scripts"][0]["text"] = None
        tour = {**shared["panoramas"][0], "player_information": information}
        self.assertEqual(bound_panorama_player_information(source, shared, tour), information)
        tour["player_information"][0]["links"][0]["url"] = "https://unrelated.example.invalid/"
        with self.assertRaisesRegex(ValueError, "Originalskript"):
            bound_panorama_player_information(source, shared, tour)
        conflict = deepcopy(page)
        conflict["scripts"][0]["text"] += "different source"
        with self.assertRaisesRegex(ValueError, "widersprüchliche"):
            bound_panorama_player_information({"pages": [page, conflict]}, shared, shared["panoramas"][0])

    def test_all_about_paragraphs_survive_and_unassigned_text_or_unsafe_link_cannot_silently_disappear(self):
        source, _, _ = attributed_source()
        page = source["pages"][0]
        base = '<div><p>Created with <a href="http://pano2vr.com/">Pano2VR</a></p>'
        page["scripts"][0]["text"] = about_script(base + "<p>© Original creator</p><p></p></div>")
        self.assertEqual([entry["text"] for entry in panorama_player_information(page)], ["Created with Pano2VR", "© Original creator"])
        for markup in [base + "visible outside paragraph</div>", base + "</div>lost original detail"]:
            page["scripts"][0]["text"] = about_script(markup)
            with self.subTest(markup=markup), self.assertRaisesRegex(ValueError, "nicht zugeordnete"):
                panorama_player_information(page)
        page["scripts"][0]["text"] = about_script('<div><p>Created with <a href="javascript:alert(1)">Pano2VR</a></p></div>')
        with self.assertRaises(SourceUnavailable):
            panorama_player_information(page)
