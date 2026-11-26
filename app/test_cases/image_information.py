from copy import deepcopy
from io import BytesIO
from unittest import TestCase

from PIL import Image

from app.agent_errors import CodexExecutionError
from app.image_information_protocol import image_information_result
from app.source_function_inventory import inventory_digest
from app.source_function_review import validate_source_function_review
from app.source_image_information import source_information_policy, source_information_ready
from app.source_information_reading import enlarged_information_image, matching_information
from app.test_cases.source_function_review import own_function_review


class ImageInformationCases(TestCase):
    def test_line_wrapping_does_not_change_facts_but_changed_numbers_still_fail(self):
        item = {"kind": "TEXT_GRAPHIC", "texts": ["Firma Beispiel", "Telefon 123 456"], "uncertain": False}
        wrapped = {**item, "texts": ["Firma", "Beispiel Telefon", "123 456"]}
        self.assertTrue(matching_information({"own": item}, {"own": wrapped}))
        self.assertFalse(matching_information({"own": item}, {"own": {**wrapped, "texts": ["Firma Beispiel Telefon 123 457"]}}))

    def test_transparent_facts_are_shown_on_light_and_dark_without_changing_opaque_or_alpha_source_pixels(self):
        original = Image.new("RGBA", (4, 2), (0, 0, 0, 0))
        original.putpixel((0, 0), (255, 255, 255, 255))
        original.putpixel((1, 0), (0, 0, 0, 255))
        original.putpixel((2, 0), (200, 100, 0, 128))
        buffer = BytesIO()
        original.save(buffer, format="PNG")
        for factor in [1, 4, 6]:
            with Image.open(BytesIO(enlarged_information_image(buffer.getvalue(), factor))) as result:
                self.assertEqual(result.size, (8 * factor, 2 * factor))
                for index, color in enumerate(["white", "black"]):
                    expected = Image.alpha_composite(Image.new("RGBA", original.size, color), original).convert("RGB")
                    for y in range(2):
                        for x in range(4):
                            self.assertEqual(result.getpixel(((x + 4 * index) * factor, y * factor)), expected.getpixel((x, y)))

    def test_temperature_unit_spacing_never_changes_numbers_units_or_other_factual_text(self):
        item = {"kind": "VISUAL_CONTENT", "texts": ["45.5 °C", "-12.0 °F", "MKA 500"], "uncertain": False}
        first = {"own": item}
        for texts in [["45.5°C", "-12.0°F", "MKA 500"], ["45.5 ° C", "-12.0 ° F", "MKA 500"]]:
            self.assertTrue(matching_information(first, {"own": {**item, "texts": texts}}))
        for changed in ["45.6°C", "45.5°F", "455°C", "45.5C", "45.5 K", "45.5°", "+45.5°C"]:
            with self.subTest(changed=changed):
                self.assertFalse(matching_information(first, {"own": {**item, "texts": [changed, "-12.0°F", "MKA 500"]}}))

    def test_saved_media_cannot_skip_new_original_information_requirements_when_generation_resumes(self):
        url = "https://example.org/contact.png"
        state = {"source": {"pages": [{"media": [{"url": url, "kind": "panorama-content"}]}]}}
        self.assertFalse(source_information_ready(state))
        state["source_information_policy"] = source_information_policy
        facts = {"source_sha256": "a" * 64, "kind": "TEXT_GRAPHIC", "texts": ["Original contact"], "uncertain": False}
        state["media_library"] = [{"url": "https://example.org/large-contact.png", "source_urls": [url], "source_information": facts}]
        self.assertTrue(source_information_ready(state))
        old = {**state, "source_information_policy": 1006}
        self.assertFalse(source_information_ready(old))
        for name, value in [("uncertain", True), ("texts", []), ("source_sha256", "invalid")]:
            changed = deepcopy(state)
            changed["media_library"][0]["source_information"][name] = value
            with self.subTest(name=name):
                self.assertFalse(source_information_ready(changed))
        state["source"]["pages"][0]["media"].append({"url": "https://example.org/other.png", "kind": "panorama-content"})
        self.assertFalse(source_information_ready(state))

    def test_outdated_graphic_information_cannot_unlock_otherwise_matching_function_evidence(self):
        review, publication = own_function_review()
        url = "https://example.org/contact.png"
        review["source"]["pages"][0]["media"].append({"url": url, "kind": "panorama-content"})
        digest = inventory_digest(review["source"])
        review["function_planning"]["source_sha256"] = digest
        review["source_functions"]["source_sha256"] = digest
        review["source_functions"]["pages"]["0"]["source_sha256"] = digest
        facts = {"source_sha256": "a" * 64, "kind": "TEXT_GRAPHIC", "texts": ["Original contact"], "uncertain": False}
        review["media_library"] = [{"url": url, "source_information": facts}]
        review["source_information_policy"] = 1004
        with self.assertRaisesRegex(ValueError, "Bildinformationen"):
            validate_source_function_review(review, review["source_functions"], 1, publication)
        review["source_information_policy"] = source_information_policy
        self.assertEqual(validate_source_function_review(review, review["source_functions"], 1, publication)["status"], "PASSED")

    def test_original_graphic_information_has_exact_reference_binding_and_never_invents_missing_text(self):
        digest = "a" * 64
        item = {"kind": "TEXT_GRAPHIC", "texts": ["Originalfirma", "+49 (0)1234 / 567 89", "Email"], "uncertain": False}
        original = deepcopy(item)
        self.assertEqual(image_information_result({"images": {digest: item}}, [digest]), {digest: original})
        self.assertEqual(item, original)
        stable = {digest: {**item, "texts": ["Rathenaustr. 6 – 8", "Tel. - (02161) 46 66 80"]}}
        alternate = {digest: {**item, "texts": ["Rathenaustr. 6 - 8", "Tel. (02161) 46 66 80"]}}
        self.assertTrue(matching_information(stable, alternate))
        for changed in [["Rathausstr. 6 – 8", "Tel. (02161) 46 66 80"], ["Rathenaustr. 68", "Tel. (02161) 46 66 80"]]:
            self.assertFalse(matching_information(stable, {digest: {**item, "texts": changed}}))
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
