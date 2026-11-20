import copy
import hashlib
from io import BytesIO
from unittest import TestCase

from PIL import Image

from app.panorama_variant_candidates import panorama_variant_candidates


def candidate_fixture():
    scenes, entries, library, assessments = [], {}, {}, {}
    for label, size, decision in [("small", 64, "RESTORE"), ("large", 128, "KEEP")]:
        urls = []
        for index in range(6):
            original = Image.new("RGB", (64, 64))
            for x in range(64):
                for y in range(64):
                    value = (x * 3 + y * 7 + index * 29) % 256
                    original.putpixel((x, y), (value, value, value))
            image = original.resize((size, size), Image.Resampling.LANCZOS)
            stream = BytesIO()
            image.save(stream, format="PNG")
            content = stream.getvalue()
            digest = hashlib.sha256(content).hexdigest()
            url = f"https://own.example.invalid/{label}-{index}.png"
            urls.append(url)
            entries[digest] = {"content": content, "source_sha256": digest}
            library[url] = {"source_sha256": digest}
            assessments[digest] = {"decision": decision, "kind": "PHOTO"}
        scenes.append({"url": f"https://own.example.invalid/{label}", "faces": urls, "face_size": size, "tile_scale": 1})
    return {"pages": [{"panoramas": [{"scenes": scenes}]}]}, entries, library, assessments


class PanoramaVariantCandidateCases(TestCase):
    def test_larger_full_cube_is_only_proposed_and_duplicate_source_occurrences_do_not_repeat_the_proposal(self):
        source, entries, library, assessments = candidate_fixture()
        source["pages"].append(copy.deepcopy(source["pages"][0]))
        result = panorama_variant_candidates(source, entries, library, assessments)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "PROPOSED")
        self.assertEqual(result[0]["source"]["size"], 64)
        self.assertEqual(result[0]["candidate"]["size"], 128)
        self.assertLess(result[0]["distance"], 0.1)
        self.assertNotIn("approved", result[0])

    def test_wrong_cube_direction_incomplete_faces_or_unapproved_target_images_do_not_become_authentic_candidates(self):
        for failure in ["direction", "missing", "quality", "url"]:
            source, entries, library, assessments = candidate_fixture()
            candidate = source["pages"][0]["panoramas"][0]["scenes"][1]
            if failure == "direction":
                candidate["faces"] = candidate["faces"][1:] + candidate["faces"][:1]
            elif failure == "missing":
                candidate["faces"] = candidate["faces"][:-1]
            elif failure == "url":
                candidate.pop("url")
            else:
                assessments[library[candidate["faces"][0]]["source_sha256"]] = {"decision": "AUTHENTIC_REQUIRED", "kind": "TECHNICAL"}
            with self.subTest(failure=failure):
                self.assertEqual(panorama_variant_candidates(source, entries, library, assessments), [])

    def test_ambiguous_similar_candidates_are_not_arbitrarily_selected(self):
        source, entries, library, assessments = candidate_fixture()
        candidate = copy.deepcopy(source["pages"][0]["panoramas"][0]["scenes"][1])
        candidate["url"] = "https://other.example.invalid/similar"
        for index, url in enumerate(candidate["faces"]):
            alias = f"https://other.example.invalid/similar-{index}.png"
            library[alias] = dict(library[url])
            candidate["faces"][index] = alias
        source["pages"][0]["panoramas"][0]["scenes"].append(candidate)
        self.assertEqual(panorama_variant_candidates(source, entries, library, assessments), [])

    def test_authentic_larger_cube_can_be_proposed_for_unresolved_technical_sources_without_approving_them(self):
        source, entries, library, assessments = candidate_fixture()
        for url in source["pages"][0]["panoramas"][0]["scenes"][0]["faces"]:
            assessments[library[url]["source_sha256"]] = {"decision": "UNRESOLVED"}
        result = panorama_variant_candidates(source, entries, library, assessments)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "PROPOSED")
        self.assertTrue(all(item["decision"] in {"KEEP", "UNRESOLVED"} for item in assessments.values()))
