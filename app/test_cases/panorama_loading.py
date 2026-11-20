import hashlib
from copy import deepcopy
from unittest import TestCase

from app.panorama_proof_contract import validate_panorama_structure
from app.source_function_tours import source_function_tours
from app.source_panorama_loading import panorama_loading_requirement, panorama_loading_texts
from app.source_runtime_texts import source_runtime_texts
from app.test_cases.panorama_function_fixtures import panorama_function_fixture

loading_script = 'this._loadingtext.ggUpdateText=function() {this.innerHTML="Loading... "+(me.player.getPercentLoaded()*100.0).toFixed(0)+"%";}'


class PanoramaLoadingCases(TestCase):
    def fixture(self):
        review, plan, page, contract, value = panorama_function_fixture()
        tour = page["capabilities"][0]["source"]
        original = {
            "url": "https://own-source.example.invalid/",
            "scripts": [{"url": "https://own-source.example.invalid/skin.js", "text": loading_script}],
            "panoramas": [tour],
            "text": ["Loading... 100%", "Loading... 0%", "Loading... 101%", "Eigene Praxis"],
        }
        review["source"] = {"pages": [original]}
        return review, plan, page, contract, value

    def test_native_original_progress_expression_binds_exact_label_and_script_bytes_without_mutating_source(self):
        review, _, _, _, _ = self.fixture()
        original = review["source"]["pages"][0]
        before = deepcopy(original)
        requirement = panorama_loading_requirement(original)
        self.assertEqual(requirement["label"], "Loading...")
        self.assertEqual(requirement["script_sha256"], hashlib.sha256(loading_script.encode()).hexdigest())
        self.assertEqual(requirement["script_url"], original["scripts"][0]["url"])
        self.assertEqual(panorama_loading_texts(original), {"Loading... 0%", "Loading... 100%"})
        self.assertEqual(source_runtime_texts(original), {"Loading... 0%", "Loading... 100%"})
        self.assertEqual(original, before)

    def test_unbound_static_or_ambiguous_loading_text_never_gets_a_runtime_waiver(self):
        review, _, _, _, _ = self.fixture()
        original = review["source"]["pages"][0]
        for change in ["missing-script", "inline-script", "static-number", "foreign-expression", "ambiguous", "no-tour", "many-tours"]:
            changed = deepcopy(original)
            if change == "missing-script":
                changed["scripts"] = []
            elif change == "inline-script":
                changed["scripts"][0]["url"] = None
            elif change == "static-number":
                changed["scripts"][0]["text"] = 'this.innerHTML="Loading... 100%"'
            elif change == "foreign-expression":
                changed["scripts"][0]["text"] = loading_script.replace("getPercentLoaded()", "getInventedPercent()")
            elif change == "ambiguous":
                changed["scripts"].append(deepcopy(changed["scripts"][0]))
            elif change == "no-tour":
                changed["panoramas"] = []
            else:
                changed["panoramas"] *= 2
            with self.subTest(change=change):
                self.assertIsNone(panorama_loading_requirement(changed))
                self.assertEqual(panorama_loading_texts(changed), set())

    def test_original_loading_obligation_changes_the_native_contract_and_requires_a_complete_own_proof(self):
        review, plan, page, previous, value = self.fixture()
        contract = source_function_tours(review, plan, page)[0]
        self.assertNotEqual(contract["contract_sha256"], previous["contract_sha256"])
        self.assertEqual(contract["loading"], panorama_loading_requirement(review["source"]["pages"][0]))
        value["contract_sha256"] = contract["contract_sha256"]
        with self.assertRaises(ValueError):
            validate_panorama_structure(value, contract)
        value["loading"] = {
            "label": "Loading...",
            "scene": contract["initial"],
            "percentages": [0, 16, 33, 50, 66, 83, 100],
            "closed": True,
            "completion_after_resources": True,
        }
        self.assertEqual(validate_panorama_structure(value, contract), value)
        for change in ["label", "scene", "percentages", "closed", "completion_after_resources", "extra"]:
            changed = deepcopy(value)
            if change in {"label", "scene"}:
                changed["loading"][change] = "different"
            elif change in {"closed", "completion_after_resources"}:
                changed["loading"][change] = False
            elif change == "percentages":
                changed["loading"][change] = [0, 100]
            else:
                changed["loading"][change] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_panorama_structure(changed, contract)
        for percentages in [[0, 50, 50, 100], [0, True, 100], [0, 50, 99], [1, 50, 100], [0, 101, 100], [0, 50.0, 100]]:
            changed = deepcopy(value)
            changed["loading"]["percentages"] = percentages
            with self.subTest(percentages=percentages), self.assertRaises(ValueError):
                validate_panorama_structure(changed, contract)
