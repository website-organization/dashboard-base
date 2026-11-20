import hashlib
import unittest
from copy import deepcopy
from unittest.mock import patch

from app.presentation_assessment import (
    assess_presentation,
    presentation_criteria,
    presentation_program_sha256,
    validate_presentation_decision,
)
from app.presentation_partitions import presentation_image_ranges
from app.source_function_inventory import inventory_digest


class PresentationPartitionCases(unittest.TestCase):
    def fixture(self, count):
        images = [b"Own original screenshot", *[f"Own actual target tile {index}".encode() for index in range(count)]]
        context = {
            "assessment_program_sha256": presentation_program_sha256(),
            "original_screenshot_sha256": hashlib.sha256(images[0]).hexdigest(),
            "target": {
                "path": "pages/own-long-page.html",
                "height": 1000 + 800 * (count - 1),
                "viewport_height": 1000,
                "tiles": [
                    {"top": index * 800, "image": {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}}
                    for index, content in enumerate(images[1:])
                ],
            },
        }
        return context, images

    def assessment(self):
        return {**{name: True for name in presentation_criteria}, "uncertain": False, "findings": []}

    def test_short_presentation_keeps_one_exact_original_and_target_call_without_partition_receipts(self):
        context, images = self.fixture(2)
        with patch("app.presentation_assessment.assess_source_functions", return_value=self.assessment()) as model:
            decision = assess_presentation(context, images)
        model.assert_called_once()
        self.assertEqual(model.call_args.args[0]["original_and_target"], context)
        self.assertEqual(model.call_args.args[2], images)
        self.assertNotIn("partitions", decision)
        self.assertTrue(validate_presentation_decision(context, decision))

    def test_long_presentation_covers_every_actual_image_with_overlap_and_preserves_last_negative_evidence(self):
        context, images = self.fixture(32)
        answers = [self.assessment() for _ in presentation_image_ranges(images)]
        answers[-1].update(media_usable=False, uncertain=True, findings=["Own last target tile is visibly clipped"])
        with patch("app.presentation_assessment.assess_source_functions", side_effect=answers) as model:
            decision = assess_presentation(context, images)
        self.assertFalse(validate_presentation_decision(context, decision))
        self.assertEqual(decision["assessment"]["findings"], answers[-1]["findings"])
        self.assertEqual(decision["partitions"][-1]["review"]["assessment"], answers[-1])
        covered, previous = set(), None
        for call in model.call_args_list:
            prompt, _, actual = call.args
            own = prompt["original_and_target"]
            section = own["image_partition"]
            start, end = section["first_tile"], section["end_tile"]
            self.assertEqual(actual, [images[0], *images[start + 1 : end + 1]])
            self.assertLessEqual(len(actual), 8)
            self.assertLessEqual(sum(map(len, actual)), 8 * 1024 * 1024)
            self.assertEqual(section["full_target_sha256"], inventory_digest(context["target"]))
            if previous is not None:
                self.assertEqual(start, previous - 1)
            covered.update(range(start, end))
            previous = end
        self.assertEqual(covered, set(range(32)))

    def test_missing_reordered_changed_or_forged_parts_and_different_image_bytes_cannot_approve_the_whole_page(self):
        context, images = self.fixture(8)
        with patch("app.presentation_assessment.assess_source_functions", return_value=self.assessment()):
            original = assess_presentation(context, images)
        for mutation in ["missing", "reordered", "gap", "digest", "aggregate", "all_parts"]:
            candidate = deepcopy(original)
            if mutation == "missing":
                candidate["partitions"].pop()
            elif mutation == "reordered":
                candidate["partitions"].reverse()
            elif mutation == "gap":
                candidate["partitions"][1]["first_tile"] += 1
            elif mutation == "digest":
                candidate["partitions"][0]["review"]["input_sha256"] = "f" * 64
            elif mutation == "aggregate":
                candidate["assessment"].update(media_usable=False, findings=["Invented total failure"])
                candidate["assessment_sha256"] = inventory_digest(candidate["assessment"])
            else:
                candidate.pop("partitions")
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_presentation_decision(context, candidate)
        with patch("app.presentation_assessment.assess_source_functions") as model:
            with self.assertRaises(ValueError):
                assess_presentation(context, [images[0], b"Changed own target", *images[2:]])
            with self.assertRaises(ValueError):
                presentation_image_ranges([b"x" * (8 * 1024 * 1024), b"target"])
            model.assert_not_called()
