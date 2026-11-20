import math
from copy import deepcopy
from unittest import TestCase

from app.function_case_protocol import validate_function_plan
from app.function_result_protocol import function_view_checks, validate_function_results
from app.panorama_proof_contract import validate_panorama_structure
from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.test_cases.panorama_function_fixtures import panorama_function_fixture


class PanoramaFunctionProtocolCases(TestCase):
    def test_panorama_cannot_be_approved_by_labels_or_reused_foreign_actions_instead_of_its_complete_original_adapter(self):
        _, plan, page, _, _ = panorama_function_fixture()
        self.assertEqual(validate_function_plan(plan, {"pages": [page]}), plan)
        for change in ["label-only", "foreign", "duplicate", "resized"]:
            changed = deepcopy(plan)
            if change == "label-only":
                changed["cases"][0]["steps"][1].update(kind="click", value="")
            elif change == "foreign":
                changed["cases"][0]["steps"][1]["value"] = "p1:panorama0"
            elif change == "resized":
                changed["cases"][0]["steps"].insert(1, {"kind": "resize", "selector": "", "value": "640,360", "attribute": ""})
            else:
                changed["cases"][0]["steps"].insert(2, deepcopy(changed["cases"][0]["steps"][1]))
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_function_plan(changed, {"pages": [page]})
        separate = deepcopy(plan)
        resize = deepcopy(plan["cases"][0])
        resize["id"] = "resize"
        resize["steps"][1] = {"kind": "resize", "selector": "", "value": "640,360", "attribute": ""}
        separate["cases"].append(resize)
        separate["capabilities"][0]["case_ids"].append("resize")
        self.assertEqual(validate_function_plan(separate, {"pages": [page]}), separate)

    def test_raw_snapshots_never_unlock_review_until_every_source_bound_image_has_an_independent_passing_comparison(self):
        _, plan, page, contract, panorama = panorama_function_fixture()
        case = {"id": "original-tour", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 200}
        result = {
            "source_sha256": "a" * 64,
            "plan_sha256": inventory_digest(plan),
            "views": [
                {"width": width, "checks": dict(function_view_checks), "cases": [deepcopy(case)], "panoramas": [deepcopy(panorama)]}
                for width in [1440, 390]
            ],
        }
        inventory = {"source_sha256": "a" * 64, "capture_complete": True}
        with self.assertRaises(ValueError):
            validate_function_results(result, plan, inventory, page, tours=[contract])
        self.assertEqual(
            validate_function_results(result, plan, inventory, page, tours=[contract], require_image_comparison=False)["status"], "PASSED"
        )
        for view in result["views"]:
            for image in view["panoramas"][0]["images"]:
                image["comparison"] = {"policy": 1, "status": "PASSED", "psnr": 35, "width": 160, "actual_width": 160, "actual_height": 100}
        self.assertEqual(validate_function_results(result, plan, inventory, page, tours=[contract])["status"], "PASSED")
        with self.assertRaises(ValueError):
            validate_function_results(result, plan, inventory, page, tours=[contract], require_image_comparison=False)
        for change in ["missing", "wrong-room", "failed-image", "wrong-contract", "missing-control"]:
            changed = deepcopy(result)
            value = changed["views"][1]["panoramas"][0]
            if change == "missing":
                value["images"].pop()
            elif change == "wrong-room":
                value["images"][0]["scene"] = "https://foreign.example.invalid/room.xml"
            elif change == "failed-image":
                value["images"][0]["comparison"]["psnr"] = 12
            elif change == "wrong-contract":
                value["contract_sha256"] = "f" * 64
            else:
                value["controls"].pop("0:keyboard")
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_function_results(changed, plan, inventory, page, tours=[contract])

    def test_original_image_and_information_changes_invalidate_the_tour_contract_instead_of_reusing_old_picture_claims(self):
        review, plan, page, contract, value = panorama_function_fixture()
        self.assertEqual(validate_panorama_structure(value, contract), value)
        review["media_library"][0]["sha256"] = "c" * 64
        changed = source_function_tours(review, plan, page)[0]
        self.assertNotEqual(changed["contract_sha256"], contract["contract_sha256"])
        with self.assertRaises(ValueError):
            validate_panorama_structure(value, changed)
        page["capabilities"][0]["source"]["skin_images"] = [{"url": "https://own-source.example.invalid/contact.png", "informative": True}]
        with self.assertRaises(ValueError):
            source_function_tours(review, plan, page)

    def test_bounded_zoom_uses_attested_image_geometry_and_rejects_raw_declared_limits_and_excessive_tilt_or_yaw(self):
        _, _, _, contract, value = panorama_function_fixture()
        scene = contract["scenes"][0]
        scene["camera"] = {
            "start": {"pan": 0, "tilt": 0, "fov": 50.87},
            "min": {"pan": -80, "tilt": -42.4737, "fov": 40},
            "max": {"pan": 80, "tilt": 42.4737, "fov": 120},
        }
        value["controls"].update({"0:minimum": "40", "0:maximum": "84.9474"})
        for image in value["images"]:
            fov = 40 if image["phase"] == "zoom-min" else 84.9474 if image["phase"] == "zoom-max" else 50.87
            image["pose"]["hfov"] = math.degrees(2 * math.atan(1.6 * math.tan(math.radians(fov) / 2)))
            image["comparison"] = {"policy": 1, "status": "PASSED", "psnr": 35, "width": 160, "actual_width": 160, "actual_height": 100}
        self.assertEqual(validate_panorama_structure(value, contract, attested=True), value)
        for change in ["reported", "fov", "tilt", "yaw", "geometry"]:
            modified = deepcopy(value)
            image = next(image for image in modified["images"] if image["phase"] == "zoom-max")
            if change == "reported":
                modified["controls"]["0:maximum"] = "120"
            elif change == "fov":
                image["pose"]["hfov"] = math.degrees(2 * math.atan(1.6 * math.tan(math.radians(120) / 2)))
            elif change == "tilt":
                image["pose"]["pitch"] = 22
            elif change == "yaw":
                image["pose"]["yaw"] = 79
            else:
                image["comparison"]["actual_width"] = 320
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_panorama_structure(modified, contract, attested=True)
