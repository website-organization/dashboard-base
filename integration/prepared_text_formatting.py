import hashlib
import json
import os
import shutil
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_files import AgentFileError
from app.agent_workspace import AgentWorkspace
from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild
from app.prepared_text_cache import canonical_prepared_files, prepare_canonical_text, prepared_format_metadata, verify_prepared_text_files
from app.prepared_text_formatter import prepared_formatter_identity
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class PreparedTextFormattingCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        approved_customer(1)
        build = database.session.query(WebsiteBuild).one()
        build.review = None
        database.session.commit()
        self.progress = BuildProgress({"build_id": build.id})
        self.progress.save("SOURCE_READY", source={"pages": []})
        self.workspace = AgentWorkspace(self.directory / "agent", "own-integration-1")
        self.workspace.apply({"files": [{"path": "index.html", "content": "<!doctype html><title>Native fixture</title>"}], "delete": []})
        root = self.directory / "repository"
        root.mkdir()
        for name in ["package.json", "justfile", ".prettierrc.json", "scripts/format-prepared.ts"]:
            destination = root / name
            destination.parent.mkdir(exist_ok=True)
            shutil.copyfile(Path("/websites") / name, destination)
        (root / "node_modules").symlink_to("/websites/node_modules", target_is_directory=True)
        self.repository = SimpleNamespace(
            root=root, slug=self.workspace.slug, environment=dict(os.environ), prepare=lambda: None, check_scope=lambda: None
        )
        self.files = {"source-panorama-own/tour.ts": 'export const original={text:"Own source",items:[1,2,3]};\n'}

    def test_actual_root_formatter_is_persistent_stable_and_reused_after_restart_without_another_formatter_call(self):
        formatted = prepare_canonical_text(self.progress, self.workspace, self.files, self.repository)
        self.assertNotEqual(formatted, self.files)
        self.workspace.apply({"files": [{"path": name, "content": content} for name, content in formatted.items()], "delete": []})
        restarted = BuildProgress({"build_id": self.progress.build_id})
        with patch("app.prepared_text_cache.run_prepared_formatter", side_effect=AssertionError("Unexpected repeated formatting")):
            self.assertEqual(prepare_canonical_text(restarted, self.workspace, self.files, self.repository), formatted)
        self.assertEqual(canonical_prepared_files(restarted.state, self.files), formatted)
        entry = prepared_format_metadata(restarted.state, self.files)["files"][next(iter(self.files))]
        self.assertEqual(entry["input_sha256"], hashlib.sha256(next(iter(self.files.values())).encode()).hexdigest())
        self.assertEqual(entry["sha256"], hashlib.sha256(next(iter(formatted.values())).encode()).hexdigest())
        self.assertEqual(canonical_prepared_files({}, self.files), self.files)

    def test_changed_raw_template_corrupt_cache_foreign_slug_and_modified_final_module_cannot_reuse_a_prepared_approval(self):
        formatted = prepare_canonical_text(self.progress, self.workspace, self.files, self.repository)
        state = deepcopy(self.progress.state)
        state["panorama_bindings"] = [{"module": next(iter(self.files))}]
        self.workspace.apply({"files": [{"path": name, "content": content} for name, content in formatted.items()], "delete": []})
        verify_prepared_text_files(state, self.workspace)
        changed = {name: content.replace("Own source", "Other source") for name, content in self.files.items()}
        with self.assertRaises(AgentFileError):
            canonical_prepared_files(state, changed)
        corrupt = deepcopy(state)
        corrupt["prepared_text_formatting"]["files"][next(iter(self.files))]["content"] += " "
        with self.assertRaises(AgentFileError):
            canonical_prepared_files(corrupt, self.files)
        self.repository.slug = "other-site"
        with self.assertRaises(AgentFileError):
            prepare_canonical_text(self.progress, self.workspace, self.files, self.repository)
        path = self.workspace.site / next(iter(self.files))
        path.write_text(path.read_text() + " ")
        with self.assertRaises(AgentFileError):
            verify_prepared_text_files(state, self.workspace)

    def test_changed_root_configuration_rebinds_canonical_files_and_an_unpinned_formatter_is_rejected(self):
        prepare_canonical_text(self.progress, self.workspace, self.files, self.repository)
        before = deepcopy(self.progress.state["prepared_text_formatting"])
        configuration = self.repository.root / ".prettierrc.json"
        configuration.write_text(json.dumps({"printWidth": 100, "trailingComma": "all"}))
        formatted = prepare_canonical_text(self.progress, self.workspace, self.files, self.repository)
        after = self.progress.state["prepared_text_formatting"]
        self.assertNotEqual(before["formatter"], after["formatter"])
        self.assertEqual(canonical_prepared_files(self.progress.state, self.files), formatted)
        package = self.repository.root / "package.json"
        value = json.loads(package.read_text())
        value["devDependencies"]["prettier"] = "0.0.0"
        package.write_text(json.dumps(value))
        with self.assertRaises(AgentFileError):
            prepared_formatter_identity(self.repository)
