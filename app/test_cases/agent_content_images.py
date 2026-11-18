import hashlib
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.agent_files import AgentFileError
from app.agent_images import image_inputs
from app.agent_workspace import AgentWorkspace


class AgentContentImageCases(TestCase):
    def test_original_information_graphic_is_bound_to_its_source_reference_prepared_content_and_current_page(self):
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "own-content-images")
            content = b"own-original-information-image"
            workspace.receive_media({"assets/own.png": content})
            url = "https://own-source.example.invalid/card.png"
            entry = {"url": url, "path": "assets/own.png", "source_content": True, "sha256": hashlib.sha256(content).hexdigest()}
            brief = {
                "original_website": {"pages": [{"media": [{"source_ref": "card"}]}], "shared_values": {"card": {"url": url}}},
                "media_library": [entry],
            }
            self.assertEqual(image_inputs(workspace, brief), [workspace.site / "assets/own.png"])
            entry["sha256"] = "0" * 64
            with self.assertRaises(AgentFileError):
                image_inputs(workspace, brief)
            brief["original_website"]["pages"] = [{"media": []}]
            self.assertEqual(image_inputs(workspace, brief), [])

    def test_information_graphics_are_not_silently_discarded_when_a_generation_batch_is_too_large(self):
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "own-content-images")
            files = {f"assets/own-{index}.png": bytes([index + 1]) for index in range(9)}
            workspace.receive_media(files)
            entries = [
                {
                    "url": "https://own-source.example.invalid/" + name,
                    "path": name,
                    "source_content": True,
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
                for name, content in files.items()
            ]
            brief = {"original_website": {"pages": [{"media": [{"url": entry["url"]} for entry in entries]}]}, "media_library": entries}
            with self.assertRaises(AgentFileError):
                image_inputs(workspace, brief)
