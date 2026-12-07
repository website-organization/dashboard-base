import base64
import json
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.admin_media_access import AdminMediaAccess
from app.build_artifact_layout import build_artifact_directory
from app.website_media_goal import run_media_goal
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class AdminMediaSelectionCases(AdminChangePhaseCase):
    def test_select_generated_image_without_inspection_or_review_and_retain_other_variants(self):
        task = self.plan["media_goals"][0]
        access = AdminMediaAccess(build_artifact_directory(self.build.id) / "selection", self.site / "original.png", lambda **values: None, [], task)
        metadata = json.loads(access.call("inspect_medium", {"variant": "original"})[-1]["text"])
        self.assertEqual((metadata["width"], metadata["height"], metadata["format"]), (40, 30, "PNG"))
        tools = {tool["name"] for tool in access.tools()}
        self.assertIn("select_medium", tools)
        self.assertNotIn("review_medium", tools)
        for size in ((120, 90), (240, 180)):
            output = BytesIO()
            Image.new("RGB", size, "navy").save(output, format="WEBP")
            access.generated({"status": "completed", "result": base64.b64encode(output.getvalue()).decode(), "generationId": str(size)})
        variants = json.loads(access.call("list_medium_variants", {})[0]["text"])
        self.assertEqual([(entry["id"], entry["width"], entry["height"]) for entry in variants], [("1", 120, 90), ("2", 240, 180)])
        access.call("select_medium", {"variant": "(240, 180)"})
        self.assertEqual([entry["status"] for entry in access.variants], ["GENERATED", "SELECTED"])
        self.assertNotIn("2", access.inspected)
        self.assertEqual((self.site / "original.png").read_bytes(), self.original)
        calls = []
        messages = iter(
            [
                {"method": "thread/goal/updated", "params": {"goal": {"status": "blocked"}}},
                {"method": "item/completed", "params": {"item": {"type": "agentMessage", "text": "Waiting for later code implementation"}}},
                {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
            ]
        )

        class Server:
            events = {"own": []}

            def request(self, method, params, deadline, **options):
                calls.append(method)
                if method == "thread/start":
                    return {"thread": {"id": "own"}}
                if method == "turn/start":
                    return {"turn": {"id": "turn"}}
                return {"goal": {"status": "blocked" if method == "thread/goal/get" else "active"}}

            def wait(self, events, deadline):
                return next(messages)

            def release(self, *args):
                return None

        with patch("app.website_media_goal.mapping_server", return_value=Server()):
            selected = run_media_goal(
                {"CODEX_BINARY": "own-boundary", "CODEX_TIMEOUT": 10}, access, "Improve portrait", "Rules", lambda **values: None
            )
        self.assertEqual(selected["id"], "2")
        self.assertEqual(len(access.variants), 2)
        self.assertNotIn("thread/goal/get", calls)

    def test_select_rejects_wrong_format_until_prepared_without_requiring_review(self):
        access = AdminMediaAccess(
            build_artifact_directory(self.build.id) / "format", self.site / "original.png", lambda **values: None, [], self.plan["media_goals"][0]
        )
        access.generated({"status": "completed", "result": base64.b64encode(self.original).decode()})
        with self.assertRaisesRegex(ValueError, "Format"):
            access.call("select_medium", {"variant": "1"})
        access.call("prepare_medium", {"variant": "1"})
        access.call("select_medium", {"variant": "2"})
        self.assertEqual(access.approved["id"], "2")

    def test_portrait_preparation_produces_exact_ratio_and_select_rejects_rounded_dimensions(self):
        for ratio in ("167:250", "334:500"):
            with self.subTest(ratio=ratio):
                task = {**self.plan["media_goals"][0], "format": "PNG", "aspect_ratio": ratio}
                directory = build_artifact_directory(self.build.id) / ratio.replace(":", "-")
                access = AdminMediaAccess(directory, self.site / "original.png", lambda **values: None, [], task)
                output = BytesIO()
                Image.new("RGBA", (1025, 1534), (0, 0, 128, 128)).save(output, format="PNG")
                access.generated({"status": "completed", "result": base64.b64encode(output.getvalue()).decode()})
                with self.assertRaisesRegex(ValueError, "Seitenverhältnis"):
                    access.call("select_medium", {"variant": "1"})
                access.call("prepare_medium", {"variant": "1"})
                access.call("select_medium", {"variant": "2"})
                self.assertEqual((access.approved["width"], access.approved["height"]), (1002, 1500))
                with Image.open(access.source_path("2")) as image:
                    self.assertEqual(image.format, "PNG")
                    pixel = image.getpixel((0, 0))
                    self.assertEqual(pixel[3], 128)
                    self.assertTrue(all(abs(actual - expected) <= 1 for actual, expected in zip(pixel[:3], (0, 0, 128), strict=True)))
                self.assertEqual(access.source_path("1").read_bytes(), output.getvalue())
                self.assertEqual((self.site / "original.png").read_bytes(), self.original)
