from copy import deepcopy
from unittest import TestCase

from app.presentation_context import presentation_paths
from app.source_information_scope import source_information_scope
from app.test_cases.source_fixtures import source_page


def panorama_review():
    digest = "a" * 64
    path = "source-panorama-" + digest[:16] + "/information.html"
    return {
        "source_presentation_policy": 1,
        "source": {
            "pages": [
                {**source_page("<p>Originalinformation</p>"), "panoramas": [{"initial": "scene", "scenes": [{"url": "scene"}], "navigation": []}]}
            ]
        },
        "response": {
            "files": [
                {"path": "index.html", "content": "<p>Originalinformation</p>"},
                {"path": path, "content": "<p>Originalinformation</p>"},
                {"path": "foreign.html", "content": "Fremde Seite"},
            ]
        },
        "panorama_bindings": [
            {"source_page": 0, "page": "index.html", "module": path.replace("information.html", "tour.ts"), "path": path, "source_sha256": digest}
        ],
    }


class PresentationPanoramaPathCases(TestCase):
    def test_native_panorama_information_is_required_visually_without_widening_original_content_scope(self):
        review = panorama_review()
        before = deepcopy(review)
        page = {"source_page": 0, "path": "index.html"}
        self.assertEqual(presentation_paths(review, page), ["index.html", review["panorama_bindings"][0]["path"]])
        self.assertEqual(source_information_scope(review, page)["paths"], ["index.html"])
        self.assertEqual(review, before)

    def test_missing_duplicate_foreign_or_unbound_panorama_information_never_satisfies_visual_coverage(self):
        for change in ["missing_binding", "missing_file", "duplicate_file", "duplicate_binding", "page", "module", "path", "source_sha256"]:
            review = panorama_review()
            binding = review["panorama_bindings"][0]
            if change == "missing_binding":
                review["panorama_bindings"] = []
            elif change == "missing_file":
                review["response"]["files"].pop(1)
            elif change == "duplicate_file":
                review["response"]["files"].append(deepcopy(review["response"]["files"][1]))
            elif change == "duplicate_binding":
                review["panorama_bindings"].append(deepcopy(binding))
            else:
                binding[change] = "foreign.html"
            with self.subTest(change=change), self.assertRaises(ValueError):
                presentation_paths(review, {"source_page": 0, "path": "index.html"})

    def test_unrelated_generated_pages_do_not_expand_presentation_and_legacy_policy_remains_explicit(self):
        review = panorama_review()
        review["source"]["pages"][0].pop("panoramas")
        review["panorama_bindings"] = []
        page = {"source_page": 0, "path": "index.html"}
        self.assertEqual(presentation_paths(review, page), ["index.html"])
        review.pop("source_presentation_policy")
        self.assertIsNone(presentation_paths(review, page))
