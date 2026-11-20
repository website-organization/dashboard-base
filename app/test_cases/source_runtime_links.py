import base64
from copy import deepcopy
from types import SimpleNamespace

from app.source_function_review import completed_original_links, source_function_review_error
from app.source_information_scope import source_information_scope
from app.source_link_cleanup import normalize_source_links
from app.source_original_links import original_link_targets
from app.source_panorama_config import panorama_configuration
from app.source_preservation import check_source_preservation
from app.source_runtime_texts import panorama_navigation_texts
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.test_cases.source_function_review import own_function_review
from app.test_cases.source_panorama import origin, panorama_xml


class SourceRuntimeLinkCases(SourceCase):
    def test_original_encoded_panorama_provenance_links_survive_cleanup_while_unrelated_external_links_are_removed(self):
        initial = origin + "start.xml"
        page = source_page("<p>Eigene Praxis</p>")
        page["panoramas"] = [{"initial": initial, "scenes": [panorama_configuration(initial, panorama_xml())], "navigation": []}]
        markup = '<div><p>Created with <a href="https://own-player.example.invalid/">Pano2VR</a></p></div>'
        encoded = base64.b64encode(markup.encode()).decode()
        page["scripts"] = [{"url": origin + "player.js", "text": 'this.panel.innerHTML=decode("' + encoded + '");'}]
        source = {"pages": [page]}
        original = deepcopy(source)
        link = '<a href="https://own-player.example.invalid/">Pano2VR</a>'
        self.files({"index.html": viewport + "<p>Eigene Praxis</p>" + link + '<a href="https://new.example.invalid/">Neu</a>'})
        self.assertEqual(original_link_targets(source), {"https://own-player.example.invalid/"})
        result = normalize_source_links(self.workspace, source)
        self.assertEqual(result["removed_unapproved_links"], 1)
        self.assertIn(link, self.workspace.files()["index.html"].decode())
        self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")
        self.assertEqual(source, original)
        changed = deepcopy(source)
        changed["pages"][0]["panoramas"] = []
        self.assertEqual(original_link_targets(changed), set())
        self.assertIn("unexpected-external-link", self.issue_codes(changed))

    def test_exact_captured_scene_labels_are_runtime_obligations_while_other_text_and_loading_remain_required(self):
        initial = origin + "start.xml"
        page = source_page("<p>Eigene Praxis</p><p>Anmeldung</p><p>Loading... 100%</p>")
        navigation = {"label": "Anmeldung", "scene": initial, "url": None}
        tour = {"initial": initial, "scenes": [panorama_configuration(initial, panorama_xml())], "navigation": [navigation]}
        page["panoramas"] = [tour]
        source = {"pages": [page]}
        original = deepcopy(source)
        content = viewport + "<p>Eigene Praxis</p><p>Loading... 100%</p>"
        self.files({"index.html": content})
        result = check_source_preservation(self.workspace, source)
        self.assertEqual(result["original_runtime_links"], "PENDING")
        self.assertEqual(result["original_text"], "PASSED")
        review = {"source": source, "response": {"files": [{"path": "index.html", "content": content}]}}
        scope = source_information_scope(review, {"path": "index.html", "source_page": 0})
        self.assertEqual(scope["texts"], ["Eigene Praxis", "Loading... 100%"])
        self.assertEqual(panorama_navigation_texts(page), {"Anmeldung"})
        self.assertEqual(source, original)
        self.files({"index.html": viewport + "<p>Eigene Praxis</p>"})
        self.assertEqual(self.issue_codes(source), ["original-text-missing"])
        for change in ["missing-navigation", "foreign-scene", "external-link", "different-label"]:
            changed = deepcopy(source)
            selected = changed["pages"][0]["panoramas"][0]
            if change == "missing-navigation":
                selected["navigation"] = []
            elif change == "foreign-scene":
                selected["navigation"][0]["scene"] = origin + "foreign.xml"
            elif change == "external-link":
                selected["navigation"][0]["url"] = "https://external.example.invalid/"
            else:
                selected["navigation"][0]["label"] = "Anderer Raum"
            with self.subTest(change=change):
                self.files({"index.html": content})
                self.assertEqual(self.issue_codes(changed), ["original-text-missing"])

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
