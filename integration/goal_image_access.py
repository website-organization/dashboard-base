import base64
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from app.build_artifact_files import write_artifact_file
from app.job_project_implementation import project_implementation_pages
from app.website_goal_access import WebsiteGoalAccess
from app.website_goal_reply import tool_reply
from app.website_goal_tools import goal_tools
from app.website_planning_validation import validate_schema


class GoalImageAccessCases(TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.site = Path(temporary.name)
        self.name = "assets/poster.png"
        (self.site / "assets").mkdir()
        output = BytesIO()
        Image.new("RGB", (40, 30), (22, 44, 66)).save(output, format="PNG")
        self.content = output.getvalue()
        write_artifact_file(self.site / self.name, self.content)
        workspace = SimpleNamespace(site=self.site, root=self.site, inventory=lambda: {self.name: len(self.content)})
        self.access = WebsiteGoalAccess(workspace, {}, {"id": "own", "path": "own.html"}, Mock(), "own", RLock(), Event())
        self.access.inputs = {"media_library": [{"path": self.name, "sha256": hashlib.sha256(self.content).hexdigest()}]}

    def test_runner_supplies_preview_and_exact_original_crop_as_native_image_content(self):
        preview = self.access.call("inspect_website_image", {"path": self.name, "box": None, "frame": 0})
        self.assertEqual(preview["metadata"]["width"], 40)
        result = self.access.call("inspect_website_image", {"path": self.name, "box": [3, 4, 8, 9], "frame": 0})
        with Image.open(BytesIO(base64.b64decode(result["image_url"].split(",", 1)[1]))) as image:
            self.assertEqual(image.size, (8, 9))
            self.assertEqual(image.getpixel((0, 0)), (22, 44, 66, 255))
        server, updates = Mock(), []
        message = {"id": "image-call", "params": {"tool": "inspect_website_image", "arguments": {"path": self.name, "box": None, "frame": 0}}}
        outcome = tool_reply(server, message, self.access, updates.append)
        reply = server.send.call_args.args[0]
        self.assertEqual([entry["type"] for entry in reply["result"]["contentItems"]], ["inputText", "inputImage"])
        self.assertTrue(outcome["success"])
        inspection = next(update["image_inspection"] for update in updates if "image_inspection" in update)
        self.assertEqual(inspection["sha256"], hashlib.sha256(self.content).hexdigest())
        self.assertNotIn("image_url", inspection)
        self.assertIn("inspect_website_image", {tool["name"] for tool in goal_tools()})

    def test_foreign_paths_symlinks_invalid_crops_and_changed_media_are_rejected(self):
        for path, box, frame in (("../poster.png", None, 0), ("/tmp/poster.png", None, 0), (self.name, [39, 0, 8, 9], 0), (self.name, None, True)):
            with self.subTest(path=path, box=box, frame=frame), self.assertRaises(ValueError):
                self.access.call("inspect_website_image", {"path": path, "box": box, "frame": frame})
        original = self.site / self.name
        original.unlink()
        original.symlink_to(self.site / "foreign.png")
        with self.assertRaises(ValueError):
            self.access.call("inspect_website_image", {"path": self.name, "box": None, "frame": 0})
        original.unlink()
        output = BytesIO()
        Image.new("RGB", (40, 30), "red").save(output, format="PNG")
        write_artifact_file(original, output.getvalue())
        with self.assertRaisesRegex(ValueError, "Mediennachweis"):
            self.access.call("inspect_website_image", {"path": self.name, "box": None, "frame": 0})

    def test_input_ranges_match_the_tool_schema_and_reconstruct_large_unicode_json(self):
        expected = {"text": "ä😀" * 600000}
        self.access.inputs = {"design": expected}
        schema = next(tool["inputSchema"] for tool in goal_tools() if tool["name"] == "read_implementation_input")
        arguments = {"name": "design", "offset": 0, "limit": 1000000}
        validate_schema(arguments, schema)
        with self.assertRaises(ValueError):
            validate_schema({**arguments, "limit": 1048577}, schema)
        with self.assertRaisesRegex(ValueError, "1048576"):
            self.access.call("read_implementation_input", {**arguments, "limit": 1048577})
        self.assertEqual(self.access.encoded_inputs, {})
        chunks = []
        while True:
            result = self.access.call("read_implementation_input", arguments)
            self.assertLessEqual(len(result["content"]), 1000000)
            chunks.append(result["content"])
            if not result["has_more"]:
                break
            self.assertGreater(result["next_offset"], arguments["offset"])
            arguments = {**arguments, "offset": result["next_offset"]}
        self.assertEqual(json.loads("".join(chunks)), expected)
        self.assertGreater(len(chunks), 1)

    def test_invalid_input_range_is_reported_with_arguments_and_reply_status(self):
        server, updates = Mock(), []
        message = {
            "id": "invalid-read",
            "params": {"tool": "read_implementation_input", "arguments": {"name": "design", "offset": 0, "limit": 1048577}},
        }
        result = tool_reply(server, message, self.access, updates.append)
        self.assertFalse(result["success"])
        failure = next(update["tool_error"] for update in updates if "tool_error" in update)
        self.assertIn("1048576", failure["error"])
        self.assertEqual(failure["arguments"]["limit"], 1048577)
        self.assertEqual(updates[-1]["tool_call"]["status"], "FAILED")
        self.assertIn("replied_at", updates[-1]["tool_call"])

    def test_page_report_exposes_the_failed_tool_and_requested_range(self):
        page = {"id": "own", "path": "own.html", "title": "Own"}
        goal = {
            "status": "RUNNING",
            "tool_call": {"tool": "read_implementation_input", "status": "FAILED", "arguments": {"limit": 1048577}, "seconds": 0.1},
            "tool_error": {"tool": "read_implementation_input", "error": "Maximum 1048576 characters"},
        }
        state = {
            "website_planning": {"DESIGN": {"data": {"pages": [page]}}},
            "project_generation": {"goals": {"own": goal}, "current_pages": ["own"]},
        }
        result = project_implementation_pages(state, {})[0]
        details = {entry["label"]: entry["value"] for entry in result["details"]}
        self.assertIn("FAILED", details["Letzter Werkzeugaufruf"])
        self.assertIn("1048577", details["Werkzeugparameter"])
        self.assertIn("1048576", details["Letzter Werkzeugfehler"])
