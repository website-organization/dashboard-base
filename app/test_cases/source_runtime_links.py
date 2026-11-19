from copy import deepcopy
from types import SimpleNamespace

from app.source_function_review import completed_original_links, source_function_review_error
from app.source_panorama_config import panorama_configuration
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.test_cases.source_function_review import own_function_review
from app.test_cases.source_panorama import origin, panorama_xml


class SourceRuntimeLinkCases(SourceCase):
    def test_captured_runtime_navigation_stays_pending_without_reclassifying_static_or_unknown_original_links(self):
        address = "http://maps.example.invalid/?query=" + "original" * 40
        page = source_page("<p>Eigene Praxis</p>")
        navigation = {"label": "Anfahrt", "scene": None, "url": address}
        initial = origin + "start.xml"
        page["panoramas"] = [{"initial": initial, "scenes": [panorama_configuration(initial, panorama_xml())], "navigation": [navigation]}]
        link = {"url": address, "text": "Anfahrt", "absolute": True, "runtime": {"kind": "PANORAMA", "initial": initial}}
        page["links"] = [link]
        source = {"pages": [page]}
        frozen = deepcopy(source)
        self.files({"index.html": viewport + "<p>Eigene Praxis</p>"})
        result = check_source_preservation(self.workspace, source)
        self.assertEqual(result["original_runtime_links"], "PENDING")
        self.assertEqual(result["original_links"], "PASSED")
        self.assertEqual(source, frozen)
        for change in ["static", "foreign-room", "foreign-target", "foreign-label"]:
            changed = deepcopy(source)
            entry = changed["pages"][0]["links"][0]
            if change == "static":
                entry.pop("runtime")
            elif change == "foreign-room":
                entry["runtime"]["initial"] = origin + "other.xml"
            elif change == "foreign-target":
                entry["url"] += "changed"
            else:
                entry["text"] = "Different original information"
            with self.subTest(change=change):
                self.assertIn("original-link-missing", self.issue_codes(changed))

    def test_pending_original_links_only_complete_after_current_full_desktop_mobile_function_proof(self):
        review, publication = own_function_review()
        review["checks"] = {"original_links": "PASSED", "original_runtime_links": "PENDING", "lint": "PASSED"}
        original = deepcopy(review)
        proof = review["source_functions"]
        build = SimpleNamespace(id=1, review=review, update_request_id=None)
        self.assertIsNotNone(source_function_review_error(build, publication))
        self.assertEqual(completed_original_links(review, proof, 1, publication)["original_runtime_links"], "PASSED")
        build.review = {**review, "checks": completed_original_links(review, proof, 1, publication)}
        self.assertIn("Nachbauplan fehlt", source_function_review_error(build, publication))
        self.assertEqual(review, original)
        for change in ["missing", "mobile", "failed", "foreign-publication"]:
            changed = deepcopy(proof)
            selected = dict(publication)
            if change == "missing":
                changed = None
            elif change == "mobile":
                changed["pages"]["0"]["views"].pop()
            elif change == "failed":
                changed["status"] = "FAILED"
            else:
                selected["source_tree"] = "d" * 40
            with self.subTest(change=change), self.assertRaises(ValueError):
                completed_original_links(review, changed, 1, selected)
        self.assertEqual(review, original)
