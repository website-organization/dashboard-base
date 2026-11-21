import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from PIL import Image, ImageDraw

from app.agent_files import AgentFileError
from app.agent_workspace import AgentWorkspace
from app.media_process import MediaUnavailable
from app.panorama_projection import panorama_original_faces, project_original_face
from app.source_panorama_bindings import panorama_binding_files
from app.source_panorama_preparation import prepare_panorama_bindings
from app.test_cases.panorama_function_fixtures import panorama_function_fixture


def original_face(size=(100, 100)):
    image = Image.new("RGB", size, "red")
    ImageDraw.Draw(image).rectangle((10, 10, 89, 89), fill=(20, 90, 160))
    output = BytesIO()
    image.save(output, format="PNG")
    content = output.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    return {"extension": ".png", "content_type": "image/png", "sha256": digest, "source_sha256": digest}, content


class PanoramaProjectionCases(TestCase):
    def test_prepared_original_modules_preserve_camera_and_paths_and_repair_only_their_own_tampered_data(self):
        review, _plan, page, _contract, _value = panorama_function_fixture()
        tour = page["capabilities"][0]["source"]
        source = {"pages": [{"url": "https://own-source.example.invalid/", "panoramas": [tour]}]}
        content = b"own projected face"
        for index, entry in enumerate(review["media_library"]):
            entry.update(path="assets/panorama-" + str(index) + ".webp", sha256=hashlib.sha256(content).hexdigest())
        files, bindings = panorama_binding_files(source, review["media_library"])
        reordered = json.loads(json.dumps(source, sort_keys=True))
        self.assertEqual(panorama_binding_files(reordered, review["media_library"]), (files, bindings))
        self.assertEqual(len(files), 3)
        self.assertIn(bindings[0]["path"], files)
        scene = next(value for name, value in files.items() if name.endswith("scene-0.ts"))
        chunks = scene.split("const data = [\n", 1)[1].split('].join("");', 1)[0].strip().removesuffix(",")
        data = json.loads("".join(json.loads("[" + chunks + "]")))
        self.assertEqual(data["camera"], tour["scenes"][0]["camera"])
        self.assertIn('new URL("../assets/panorama-0.webp", import.meta.url)', scene)
        progress = SimpleNamespace(state={"stage": "SOURCE_MEDIA", "source": source, **review})
        progress.state["response"] = {"files": [{"path": "main.ts", "content": "old imports"}], "delete": []}
        saves = []
        progress.save = lambda stage, **values: (progress.state.update(stage=stage, **values), saves.append(stage))
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "own-rundgang")
            workspace.receive_media({entry["path"]: content for entry in review["media_library"]})
            unrelated = workspace.site / "own-unrelated.ts"
            unrelated.write_text("export const value = 7;")
            prepare_panorama_bindings(progress, workspace)
            self.assertEqual(progress.state["panorama_bindings"], bindings)
            self.assertNotIn("response", progress.state)
            progress.state["response"] = {"files": [], "delete": []}
            module = workspace.site / bindings[0]["module"]
            module.write_text("export const tour = null;")
            prepare_panorama_bindings(progress, workspace)
            self.assertIn("response", progress.state)
            self.assertEqual(module.read_text(), files[bindings[0]["module"]])
            self.assertEqual(unrelated.read_text(), "export const value = 7;")
            self.assertEqual(saves, ["SOURCE_MEDIA"])
            tour["scenes"][0]["camera"]["start"]["pan"] = 2
            prepare_panorama_bindings(progress, workspace)
            self.assertFalse(module.exists())
            self.assertTrue((workspace.site / progress.state["panorama_bindings"][0]["module"]).is_file())
            self.assertEqual(unrelated.read_text(), "export const value = 7;")
            Path(workspace.site / review["media_library"][0]["path"]).write_bytes(b"changed")
            with self.assertRaises(AgentFileError):
                prepare_panorama_bindings(progress, workspace)
        with self.assertRaises(ValueError):
            panorama_binding_files(source, review["media_library"][1:])

    def test_original_overscan_is_projected_without_reinventing_image_content_and_keeps_original_identity(self):
        metadata, content = original_face()
        projected, output = project_original_face(metadata, content, {"scale": 1.25, "size": 100})
        self.assertEqual(projected["source_sha256"], metadata["source_sha256"])
        self.assertEqual(projected["sha256"], hashlib.sha256(output).hexdigest())
        self.assertEqual(projected["content_type"], "image/webp")
        with Image.open(BytesIO(output)) as image:
            self.assertEqual(image.size, (80, 80))
            for point in [(20, 20), (40, 40), (60, 60)]:
                self.assertTrue(all(abs(actual - expected) <= 3 for actual, expected in zip(image.getpixel(point), (20, 90, 160), strict=True)))
        self.assertEqual(project_original_face(metadata, content, {"scale": 1, "size": 100}), (metadata, content))
        for mode in ["RGB", "RGBA"]:
            original = Image.new(mode, (100, 100))
            for x in range(100):
                for y in range(100):
                    pixel = ((x * 29) % 256, (y * 37) % 256, ((x + y) * 43) % 256)
                    original.putpixel((x, y), (*pixel, (x * y * 7) % 256) if mode == "RGBA" else pixel)
            stream = BytesIO()
            original.save(stream, format="PNG")
            content = stream.getvalue()
            digest = hashlib.sha256(content).hexdigest()
            _, output = project_original_face({**metadata, "sha256": digest, "source_sha256": digest}, content, {"scale": 1.25, "size": 100})
            expected = original.resize((80, 80), Image.Resampling.LANCZOS, box=(10, 10, 90, 90))
            with Image.open(BytesIO(output)) as decoded, self.subTest(mode=mode):
                self.assertEqual(decoded.mode, mode)
                self.assertEqual(decoded.tobytes(), expected.tobytes())

    def test_conflicting_original_geometry_and_uncovered_or_non_square_faces_fail_without_fabricated_pixels(self):
        source = {
            "pages": [
                {
                    "panoramas": [
                        {
                            "scenes": [
                                {"faces": ["https://own-source.example.invalid/face.jpg"], "tile_scale": 1.1, "face_size": 100},
                                {"faces": ["https://own-source.example.invalid/face.jpg"], "tile_scale": 1.2, "face_size": 100},
                            ]
                        }
                    ]
                }
            ]
        }
        with self.assertRaises(MediaUnavailable):
            panorama_original_faces(source)
        metadata, content = original_face()
        for geometry in [{"scale": 0.9, "size": 100}, {"scale": float("nan"), "size": 100}, {"scale": 1.25, "size": 800}]:
            with self.subTest(geometry=geometry), self.assertRaises(MediaUnavailable):
                project_original_face(metadata, content, geometry)
        metadata, content = original_face((100, 80))
        with self.assertRaises(MediaUnavailable):
            project_original_face(metadata, content, {"scale": 1.25, "size": 100})
