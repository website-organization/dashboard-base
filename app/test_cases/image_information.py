from copy import deepcopy
from unittest import TestCase

from app.agent_errors import CodexExecutionError
from app.image_information_protocol import image_information_result
from app.source_image_information import source_information_policy, source_information_ready


class ImageInformationCases(TestCase):
    def test_saved_media_cannot_skip_new_original_information_requirements_when_generation_resumes(self):
        url = "https://example.org/contact.png"
        state = {"source": {"pages": [{"media": [{"url": url, "kind": "panorama-content"}]}]}}
        self.assertFalse(source_information_ready(state))
        state["source_information_policy"] = source_information_policy
        facts = {"source_sha256": "a" * 64, "kind": "TEXT_GRAPHIC", "texts": ["Original contact"], "uncertain": False}
        state["media_library"] = [{"url": "https://example.org/large-contact.png", "source_urls": [url], "source_information": facts}]
        self.assertTrue(source_information_ready(state))
        for name, value in [("uncertain", True), ("texts", []), ("source_sha256", "invalid")]:
            changed = deepcopy(state)
            changed["media_library"][0]["source_information"][name] = value
            with self.subTest(name=name):
                self.assertFalse(source_information_ready(changed))
        state["source"]["pages"][0]["media"].append({"url": "https://example.org/other.png", "kind": "panorama-content"})
        self.assertFalse(source_information_ready(state))

    def test_original_graphic_information_has_exact_reference_binding_and_never_invents_missing_text(self):
        digest = "a" * 64
        item = {"kind": "TEXT_GRAPHIC", "texts": ["Originalfirma", "+49 (0)1234 / 567 89", "Email"], "uncertain": False}
        original = deepcopy(item)
        self.assertEqual(image_information_result({"images": {digest: item}}, [digest]), {digest: original})
        self.assertEqual(item, original)
        for change in ["missing", "foreign", "kind", "empty", "multiline", "oversized", "certainty", "decorative"]:
            value = {"images": {digest: deepcopy(item)}}
            if change == "missing":
                value["images"] = {}
            elif change == "foreign":
                value["images"]["b" * 64] = value["images"].pop(digest)
            elif change == "kind":
                value["images"][digest]["kind"] = "GENERATED_FACTS"
            elif change == "empty":
                value["images"][digest]["texts"] = []
            elif change == "multiline":
                value["images"][digest]["texts"] = ["Original\nmit neuer Zeile"]
            elif change == "oversized":
                value["images"][digest]["texts"] = ["x" * 301]
            elif change == "certainty":
                value["images"][digest]["uncertain"] = "false"
            else:
                value["images"][digest]["kind"] = "DECORATIVE"
            with self.subTest(change=change), self.assertRaises(CodexExecutionError):
                image_information_result(value, [digest])
