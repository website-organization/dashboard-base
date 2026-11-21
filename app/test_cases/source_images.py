import base64
import json
import subprocess
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from app.assessment_documents import prepare_assessment_documents
from app.assessment_images import MissingImageInspection, verify_assessment_images
from app.source_image_server import SourceImageReader


class SourceImageCases(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.path = self.root / "original-0.png"
        image = Image.new("RGB", (4, 3))
        self.colors = [(index * 20, index, 255 - index) for index in range(12)]
        image.putdata(self.colors)
        image.save(self.path)
        self.path.chmod(0o600)
        self.original = self.path.read_bytes()
        animation = self.root / "original-1.gif"
        Image.new("RGB", (4, 3), "red").save(animation, save_all=True, append_images=[Image.new("RGB", (4, 3), "blue")], duration=100, loop=0)
        animation.chmod(0o600)
        _, self.command, self.bundle = prepare_assessment_documents(self.root, {"own": "source"}, ["codex", "exec"], [self.path, animation])
        self.reader = SourceImageReader(self.bundle.manifest_path)

    def test_crop_rotation_and_animation_preserve_exact_original_pixels_and_verifiable_receipts(self):
        result = self.reader.inspect({"image": 0, "box": [1, 0, 2, 2], "rotation": 90, "scale": 2})
        image = Image.open(BytesIO(base64.b64decode(result[1]["data"])))
        self.assertEqual(image.size, (4, 4))
        for point, index in [((0, 0), 2), ((3, 0), 6), ((0, 3), 1), ((3, 3), 5)]:
            self.assertEqual(image.getpixel(point), (*self.colors[index], 255))
        animated = self.reader.inspect({"image": 1, "box": [0, 0, 4, 3], "frame": 1})
        self.assertEqual(Image.open(BytesIO(base64.b64decode(animated[1]["data"]))).getpixel((0, 0)), (0, 0, 255, 255))
        verify_assessment_images(self.bundle, True)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertIn('mcp_servers.original_documents.enabled_tools=["read_source_documents", "inspect_source_image"]', self.command)

    def test_foreign_references_invalid_transforms_and_changed_or_linked_files_are_rejected(self):
        invalid = [
            {"image": 2, "box": [0, 0, 1, 1]},
            {"image": True, "box": [0, 0, 1, 1]},
            {"image": 0, "box": [-1, 0, 1, 1]},
            {"image": 0, "box": [0, 0, 5, 3]},
            {"image": 0, "box": [0, 0, 1, 1], "rotation": 45},
            {"image": 0, "box": [0, 0, 1, 1], "scale": 5},
            {"image": 0, "box": [0, 0, 1, 1], "frame": 1},
            {"image": 0, "box": [0, 0, 1, 1], "path": "/auth/auth.json"},
        ]
        for arguments in invalid:
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                self.reader.inspect(arguments)
        self.assertFalse(self.reader.audit.exists())
        self.path.write_bytes(self.original + b"changed")
        with self.assertRaises(ValueError):
            self.reader.inspect({"image": 0, "box": [0, 0, 1, 1]})
        self.path.write_bytes(self.original)
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            SourceImageReader(self.bundle.manifest_path)
        self.path.chmod(0o600)
        self.path.unlink()
        self.path.symlink_to(self.bundle.manifest_path)
        with self.assertRaises(OSError):
            SourceImageReader(self.bundle.manifest_path)

    def test_required_and_forged_inspection_receipts_cannot_pass(self):
        with self.assertRaises(MissingImageInspection):
            verify_assessment_images(self.bundle, True)
        self.reader.inspect({"image": 0, "box": [0, 0, 2, 2]})
        original = self.reader.audit.read_text()
        proof = json.loads(original)
        proof["png_sha256"] = "0" * 64
        self.reader.audit.write_text(json.dumps(proof) + "\n")
        with self.assertRaises(MissingImageInspection):
            verify_assessment_images(self.bundle, True)
        self.reader.audit.write_text(original * 65)
        with self.assertRaises(MissingImageInspection):
            verify_assessment_images(self.bundle, True)
        self.reader.audit.write_text(original * 64)
        with (
            patch.object(self.reader, "render", side_effect=AssertionError("No excess image decoding")),
            self.assertRaisesRegex(ValueError, "Anzahl"),
        ):
            self.reader.inspect({"image": 0, "box": [0, 0, 1, 1]})

    def test_stdio_returns_real_image_content_and_exposes_no_unbound_file_tool(self):
        requests = [
            {"id": 1, "method": "tools/list"},
            {"id": 2, "method": "tools/call", "params": {"name": "inspect_source_image", "arguments": {"image": 0, "box": [1, 0, 2, 2]}}},
            {"id": 3, "method": "tools/call", "params": {"name": "read_file", "arguments": {"path": "/auth/auth.json"}}},
        ]
        process = subprocess.run(
            [
                json.loads(next(value.split("=", 1)[1] for value in self.command if value.startswith("mcp_servers.original_documents.command="))),
                *json.loads(next(value.split("=", 1)[1] for value in self.command if value.startswith("mcp_servers.original_documents.args="))),
            ],
            input="".join(json.dumps({"jsonrpc": "2.0", **request}) + "\n" for request in requests),
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        responses = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertEqual([tool["name"] for tool in responses[0]["result"]["tools"]], ["read_source_documents", "inspect_source_image"])
        content = responses[1]["result"]["content"]
        self.assertEqual([entry["type"] for entry in content], ["text", "image"])
        self.assertEqual(Image.open(BytesIO(base64.b64decode(content[1]["data"]))).size, (2, 2))
        self.assertEqual(responses[2]["error"]["code"], -32602)
        verify_assessment_images(self.bundle, True)
