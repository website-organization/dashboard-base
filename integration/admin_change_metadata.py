from copy import deepcopy
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.admin_change_design import design_admin_change
from app.admin_change_inventory import change_media_inventory
from app.admin_change_plan import plan_admin_change, validate_change_plan
from app.admin_change_workspace import AdminChangeWorkspace
from app.build_artifact_files import write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class AdminChangeMetadataCases(AdminChangePhaseCase):
    def workspace(self):
        return AdminChangeWorkspace(build_artifact_directory(self.build.id), self.owner.slug)

    def test_design_and_planning_receive_real_image_dimensions_without_visual_inspection(self):
        output = BytesIO()
        Image.new("RGB", (1002, 1500), "blue").save(output, format="PNG")
        write_artifact_file(self.site / "original.png", output.getvalue())
        write_artifact_file(self.site / "display.tsx", b'export default <img src="original.png" width="668" height="1000" />;')
        workspace = self.workspace()
        prompts = []

        def assess(progress, current, phase, prompt, schema):
            prompts.append(prompt)
            self.assertEqual(current, workspace)
            return deepcopy(self.design if phase == 5 else self.plan)

        with (
            patch("app.admin_change_design.project_agent_instructions", return_value="Designregeln"),
            patch("app.admin_change_plan.project_agent_instructions", return_value="Planungsregeln"),
        ):
            design_admin_change(self.progress, workspace, assess)
            plan_admin_change(self.progress, workspace, assess)
        self.assertEqual(len(prompts), 2)
        for prompt in prompts:
            image = next(entry for entry in prompt["media_inventory"] if entry["path"] == "original.png")
            self.assertEqual((image["width"], image["height"], image["format"]), (1002, 1500, "PNG"))
            self.assertEqual(image["bytes"], len(output.getvalue()))
        self.assertIn('width="668"', next(entry["content"] for entry in prompts[0]["website_code"] if entry["path"] == "display.tsx"))

    def test_unreadable_images_and_vectors_have_explicitly_unknown_raster_dimensions(self):
        write_artifact_file(self.site / "broken.png", b"invalid image")
        write_artifact_file(self.site / "icon.svg", b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 20"/>')
        inventory = {entry["path"]: entry for entry in change_media_inventory(self.workspace())}
        self.assertIsNone(inventory["broken.png"]["width"])
        self.assertIsNone(inventory["broken.png"]["height"])
        self.assertIn("image_metadata_error", inventory["broken.png"])
        self.assertIsNone(inventory["icon.svg"]["width"])
        self.assertEqual(inventory["icon.svg"]["format"], "SVG")
        self.assertEqual((inventory["original.png"]["width"], inventory["original.png"]["height"]), (40, 30))

    def test_technical_check_identifiers_are_valid_and_duplicate_checks_remain_invalid(self):
        plan = deepcopy(self.plan)
        plan["checks"][0]["id"] = "technical-changes"
        result = validate_change_plan(plan, True, self.workspace())
        self.assertEqual(result["checks"][0]["id"], "technical-changes")
        plan["checks"].append(deepcopy(plan["checks"][0]))
        with self.assertRaisesRegex(ValueError, "doppelte Elementkennungen"):
            validate_change_plan(plan, True, self.workspace())
