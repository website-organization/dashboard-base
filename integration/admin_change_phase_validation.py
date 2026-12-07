import base64
from copy import deepcopy
from io import BytesIO
from threading import Event, RLock
from unittest.mock import patch

from PIL import Image

from app.admin_change_access import AdminChangeAccess
from app.admin_change_implementation import admin_implementation_inputs
from app.admin_change_plan import plan_admin_change, validate_change_plan
from app.admin_change_workspace import AdminChangeWorkspace
from app.admin_media_access import AdminMediaAccess
from app.build_artifact_layout import build_artifact_directory
from app.website_file_claims import WebsiteFileClaims
from app.website_media_goal import run_media_goal
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class ActualAdminChangeValidationCases(AdminChangePhaseCase):
    def workspace(self):
        return AdminChangeWorkspace(build_artifact_directory(self.build.id), self.owner.slug)

    def test_planning_requires_design_and_rejects_invalid_media_targets_sources_and_bindings(self):
        workspace = self.workspace()
        with self.assertRaisesRegex(ValueError, "Design"):
            plan_admin_change(self.progress, workspace, lambda *args: self.fail("No design must stop before model work"))
        validate_change_plan(self.plan, True, workspace)
        changes = [
            ("source", "missing.png"),
            ("target", "original.png"),
            ("target", "../foreign.webp"),
            ("format", "PNG"),
            ("source", "first.css"),
            ("source", "second.webp"),
        ]
        for field, value in changes:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                plan = deepcopy(self.plan)
                plan["media_goals"][0][field] = value
                validate_change_plan(plan, True, workspace)
        for field, value in (("media_ids", ["unknown"]), ("files", ["first.webp"]), ("depends_on", ["first"])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                plan = deepcopy(self.plan)
                plan["goals"][0][field] = value
                validate_change_plan(plan, True, workspace)

    def test_implementation_cannot_edit_or_sharpen_images_and_rejects_missing_or_changed_prepared_media(self):
        workspace = self.workspace()
        task = self.plan["goals"][0]
        access = AdminChangeAccess(workspace, task, WebsiteFileClaims(workspace.directory, media=True), "own", RLock(), Event())
        self.assertNotIn("sharpen_website_image", {entry["name"] for entry in access.tools()})
        self.assertFalse(access.writable("original.png"))
        task["files"].append("original.png")
        self.assertFalse(access.writable("original.png"))
        with self.assertRaises(ValueError):
            access.call("sharpen_website_image", {})
        self.progress.state["admin_change"]["design"] = self.design
        with self.assertRaisesRegex(ValueError, "Medien"):
            admin_implementation_inputs(self.progress, workspace, task)
        self.progress.state["prepared_media_bindings"] = [{"id": "first", "approved_path": "original.png", "sha256": "0" * 64}]
        with self.assertRaisesRegex(ValueError, "verändert"):
            admin_implementation_inputs(self.progress, workspace, task)

    def test_terra_session_has_media_tools_image_generation_and_no_original_image_for_new_media(self):
        directory = build_artifact_directory(self.build.id) / "own-new-medium"
        access = AdminMediaAccess(directory, None, lambda **values: None, [], self.plan["media_goals"][1])
        image = BytesIO()
        Image.new("RGB", (40, 30), "green").save(image, format="WEBP")
        access.generated({"status": "completed", "result": base64.b64encode(image.getvalue()).decode()})
        with self.assertRaises(ValueError):
            access.call("review_medium", {"variant": "1", "fulfilled": True, "review": "Not yet inspected"})
        access.call("inspect_medium", {"variant": "1"})
        access.call("review_medium", {"variant": "1", "fulfilled": True, "review": "Actual variant matches the task"})
        requests = []

        class Server:
            events = {"own": []}

            def request(self, method, params, deadline, **options):
                requests.append((method, params))
                if method == "thread/start":
                    return {"thread": {"id": "own"}}
                if method == "turn/start":
                    return {"turn": {"id": "turn"}}
                return {"goal": {"status": "complete"}}

            def wait(self, events, deadline):
                return {"method": "turn/completed", "params": {"turn": {"status": "completed"}}}

            def release(self, *args):
                return None

        with patch("app.website_media_goal.mapping_server", return_value=Server()):
            approved = run_media_goal(
                {"CODEX_BINARY": "own-model-boundary", "CODEX_TIMEOUT": 10}, access, "Prepare medium", "Design rules", lambda **values: None
            )
        self.assertEqual(approved["id"], "1")
        start = next(params for method, params in requests if method == "thread/start")
        turn = next(params for method, params in requests if method == "turn/start")
        self.assertEqual((start["model"], turn["model"]), ("gpt-6.1-terra", "gpt-6.1-terra"))
        self.assertTrue(start["config"]["features.image_generation"])
        self.assertIn("sharpen_medium", {entry["name"] for entry in start["dynamicTools"]})
        self.assertEqual([entry["type"] for entry in turn["input"]], ["text"])
