import hashlib

from app.agent_files import AgentFileError
from app.agent_prompt_snapshot import prompt_snapshot
from app.build_artifact_records import persist_artifact_record, required_artifact
from app.source_catalog_content import check_catalog_mounts
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import viewport
from app.website_validation import SiteValidationError
from integration.source_catalog_fixture import CatalogIntegrationCase


class PreparedCatalogBindingCases(CatalogIntegrationCase):
    def test_catalog_preparation_requires_its_current_archive_and_preserves_unrelated_website_files(self):
        original = self.progress.state["original_snapshot"]
        self.progress.state["original_snapshot"] = {"source_sha256": "0" * 64}
        with self.assertRaisesRegex(AgentFileError, "aktuellen gesicherten"):
            prepare_catalog_bindings(self.progress, self.workspace)
        self.progress.state["original_snapshot"] = original
        prepare_catalog_bindings(self.progress, self.workspace)
        self.mount()
        module = self.progress.state["catalog_bindings"][0]["module"]
        expected = (self.workspace.site / module).read_bytes()
        (self.workspace.site / module).write_text("changed")
        prepare_catalog_bindings(self.progress, self.workspace)
        self.assertEqual((self.workspace.site / module).read_bytes(), expected)
        self.assertIn("OurCompany", (self.workspace.site / "index.html").read_text())
        entries = prompt_snapshot(self.workspace, {"catalog_bindings": self.progress.state["catalog_bindings"]})
        prepared = next(entry for entry in entries if entry["path"] == module)
        self.assertTrue(prepared["prepared"])
        self.assertNotIn("content", prepared)
        self.assertEqual(prepared["bytes"], len(expected))

    def test_catalog_mount_and_runtime_labels_remain_pending_until_actual_browser_state_proof(self):
        prepare_catalog_bindings(self.progress, self.workspace)
        self.mount()
        bindings = self.progress.state["catalog_bindings"]
        result = check_source_preservation(self.workspace, self.source, catalog_bindings=bindings)
        self.assertEqual((result["original_text"], result["original_catalogs"]), ("PASSED", "PENDING"))
        path = self.workspace.site / "index.html"
        path.write_text(viewport + "\n<p>OurCompany</p>\n")
        with self.assertRaises(SiteValidationError) as failure:
            check_catalog_mounts(self.workspace, self.source, bindings)
        self.assertEqual(failure.exception.feedback["issues"][0]["code"], "original-catalog-mount-missing")
        self.mount()
        (self.workspace.site / "assets/own.png").write_bytes(b"changed")
        with self.assertRaisesRegex(AgentFileError, "unverändertes"):
            prepare_catalog_bindings(self.progress, self.workspace)
        (self.workspace.site / "assets/own.png").write_bytes(self.image)
        row = required_artifact("resources", None, sha256=hashlib.sha256(self.fragment).hexdigest())
        row.content = b"changed"
        persist_artifact_record(row)
        with self.assertRaisesRegex(AgentFileError, "Original-Produktantwort"):
            prepare_catalog_bindings(self.progress, self.workspace)
