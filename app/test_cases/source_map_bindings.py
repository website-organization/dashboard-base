import copy
import hashlib
import json
from html import escape
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.agent_prompt_snapshot import prompt_snapshot
from app.agent_workspace import AgentWorkspace
from app.source_map_bindings import map_binding_files
from app.source_map_mounts import check_map_mounts
from app.source_map_preparation import prepare_map_bindings
from app.source_preservation import SourceFunctionUnavailable
from app.source_umap_document import umap_configuration
from app.website_validation import SiteValidationError
from integration.umap_fixture import collect_umap_fixture, layer_url, map_url, umap_documents


def prepared_map_fixture():
    documents = umap_documents()
    configuration = umap_configuration(map_url, documents[map_url])["configuration"]
    configuration["properties"]["tilelayers"] = [
        {"name": "OpenStreetMap", "url_template": "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "attribution": "OpenStreetMap"}
    ]
    documents[map_url] = ('<script id="map-settings" data-settings="' + escape(json.dumps(configuration), quote=True) + '"></script>').encode()
    layer = json.loads(documents[layer_url])
    layer["features"][0]["properties"]["description"] += '\n<img src="https://own.example.invalid/photo.png" alt="Original image">'
    documents[layer_url] = json.dumps(layer).encode()
    with patch("app.source_capture_archive.capture", None):
        source = collect_umap_fixture(documents)[0]
    content = b"own prepared original image"
    media = {
        "url": "https://own.example.invalid/photo.png",
        "path": "assets/original.png",
        "width": 320,
        "height": 240,
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    return source, media, content


class SourceMapBindingCases(TestCase):
    def original(self):
        return prepared_map_fixture()

    def test_prepared_map_modules_resume_unchanged_and_restore_only_bound_files_without_claiming_runtime_approval(self):
        source, media, content = self.original()
        frozen = copy.deepcopy(source)
        files, bindings = map_binding_files(source, [media])
        self.assertEqual(source, frozen)
        self.assertFalse(bindings[0]["complete_function_approval"])
        self.assertEqual(bindings[0]["locations"], 1)
        module_text = next(value for name, value in files.items() if name.endswith("location-0.ts"))
        self.assertIn('new URL("../assets/original.png?no-inline", import.meta.url)', module_text)
        progress = SimpleNamespace(state={"stage": "SOURCE_MEDIA", "source": source, "media_library": [media]}, verify=lambda: None)
        saves = []
        progress.save = lambda stage, **values: (progress.state.update(stage=stage, **values), saves.append(stage))
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "own-map")
            workspace.receive_media({media["path"]: content})
            workspace.site.joinpath("index.html").write_text('<html><div data-source-map-root="' + bindings[0]["prefix"] + '"></div></html>')
            unrelated = workspace.site / "unrelated.ts"
            unrelated.write_text("export const own = 7;")
            prepare_map_bindings(progress, workspace)
            self.assertEqual(progress.state["map_bindings"], bindings)
            check_map_mounts(workspace, source, bindings)
            snapshots = {entry["path"]: entry for entry in prompt_snapshot(workspace, {"map_bindings": bindings})}
            self.assertTrue(all(snapshots[name].get("prepared") and "content" not in snapshots[name] for name in bindings[0]["files"]))
            module = workspace.site / bindings[0]["module"]
            module.write_text("export const mount = null;")
            with self.assertRaises(SiteValidationError):
                check_map_mounts(workspace, source, bindings)
            prepare_map_bindings(progress, workspace)
            self.assertEqual(module.read_text(), files[bindings[0]["module"]])
            self.assertEqual(unrelated.read_text(), "export const own = 7;")
            self.assertEqual(saves, ["SOURCE_MEDIA"])
            workspace.site.joinpath(media["path"]).write_bytes(b"changed")
            with self.assertRaises(SourceFunctionUnavailable):
                prepare_map_bindings(progress, workspace)
            self.assertEqual(progress.state["source_review_step"], "original_maps")
            self.assertEqual(progress.state["stage"], "SOURCE_REVIEW")

    def test_map_binding_identity_includes_actual_image_bytes_and_missing_source_mounts_or_media_never_pass(self):
        source, media, _ = self.original()
        _, bindings = map_binding_files(source, [media])
        _, changed = map_binding_files(source, [{**media, "sha256": "0" * 64}])
        self.assertNotEqual(bindings[0]["source_sha256"], changed[0]["source_sha256"])
        with self.assertRaises(ValueError):
            map_binding_files(source, [])
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "own-map")
            with self.assertRaises(SiteValidationError):
                check_map_mounts(workspace, source, [])
        changed = copy.deepcopy(source)
        changed["pages"][0].pop("embedded_map_assets")
        with self.assertRaises(ValueError):
            map_binding_files(changed, [media])
