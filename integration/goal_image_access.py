import base64
import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from PIL import Image

from app.build_artifact_files import write_artifact_file
from app.website_goal_access import WebsiteGoalAccess
from app.website_goal_reply import tool_reply
from app.website_goal_tools import goal_tools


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
        self.assertEqual(updates[0]["image_inspection"]["sha256"], hashlib.sha256(self.content).hexdigest())
        self.assertNotIn("image_url", updates[0]["image_inspection"])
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
