import hashlib
import json
from types import SimpleNamespace
from unittest.mock import patch

from app.acceptance_preview import finish_acceptance
from app.build_artifact_files import artifact_directory
from app.build_artifact_records import artifact_records, save_artifact_record
from app.build_artifact_state import load_build_state, store_build_state
from app.build_website_artifacts import finalize_website_artifact, pipeline_workspace, store_website_artifact
from app.database import database
from app.models import Customer, WebsiteBuild
from app.presentation_storage import store_presentation_image
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class BuildWorkspaceLayoutCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        customer = approved_customer(1)
        self.lead_id = database.session.get(Customer, customer.id).target_id
        self.build = database.session.query(WebsiteBuild).one()
        self.progress = SimpleNamespace(build_id=self.build.id, state={"pipeline": {"round": 1, "phase": 2}})
        self.site = self.directory / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("First website")
        (self.site / "photo.png").write_bytes(b"own-binary-image")
        self.workspace = SimpleNamespace(site=self.site)

    def test_complete_code_and_binary_media_survive_between_rounds_and_final_copy(self):
        root = artifact_directory(self.build.id)
        self.assertEqual(root.parts[-2:], (str(self.lead_id), "initiale_vorschau_erstellung"))
        store_website_artifact(self.progress, self.workspace, "a" * 40)
        first = root / "schleife_1" / "phase_3" / "website"
        self.assertEqual((first / "photo.png").read_bytes(), b"own-binary-image")
        self.assertFalse((root.parent / "finale_vorschau").exists())
        self.progress.state["pipeline"]["round"] = 2
        (self.site / "index.html").write_text("Corrected website")
        (self.site / "photo.png").unlink()
        (self.site / "manual.pdf").write_bytes(b"own-pdf-bytes")
        store_website_artifact(self.progress, self.workspace, "b" * 40)
        self.build.review = self.progress.state
        publication = {"source_tree": "b" * 40, "commit": "c" * 40}
        finalize_website_artifact(self.build, publication)
        final = root.parent / "finale_vorschau"
        self.assertEqual((final / "index.html").read_text(), "Corrected website")
        self.assertEqual((final / "manual.pdf").read_bytes(), b"own-pdf-bytes")
        self.assertFalse((final / "photo.png").exists())
        self.assertEqual((first / "index.html").read_text(), "First website")
        self.assertEqual(json.loads((root.parent / "finale_vorschau.json").read_text())["round"], 2)
        (final / "index.html").write_text("Independent copy")
        self.assertEqual((root / "schleife_2" / "phase_3" / "website" / "index.html").read_text(), "Corrected website")

    def test_five_phase_outputs_are_separate_and_old_rounds_remain_readable(self):
        root = artifact_directory(self.build.id)
        values = [
            {"source": {"pages": ["Own source"]}},
            {"rebuild_plan": {"pages": ["Own rebuild plan"]}},
            {"validation_error": "Own implementation finding"},
            {"acceptance": {"plan": {"checks": ["Own test case"]}}},
            {"acceptance": {"checks": {"browser": {"status": "FAILED"}}}},
        ]
        for phase, value in enumerate(values):
            state = {**value, "pipeline": {"round": 1, "phase": phase}}
            store_build_state(self.build.id, state)
        files = [root / "schleife_1" / ("phase_" + str(number)) / "ergebnis.json" for number in range(1, 6)]
        original = [path.read_bytes() for path in files]
        self.assertEqual(json.loads(original[3])["acceptance_plan"]["checks"], ["Own test case"])
        save_artifact_record("plans", self.build.id, input_sha256="own-plan", record={"page": 1})
        state = {"pipeline": {"round": 2, "phase": 1}, "rebuild_plan": {"reused": True}}
        store_build_state(self.build.id, state)
        self.assertEqual([path.read_bytes() for path in files], original)
        self.assertEqual(load_build_state(self.build.id, None), state)
        reference = artifact_records("plans", self.build.id)[0]._files["record"]["file"]
        self.assertTrue(reference.startswith("schleife_1/phase_2/"))
        self.assertIn(reference, (root / "schleife_2" / "phase_2" / "ergebnis.json").read_text())

    def test_unapproved_or_modified_candidate_cannot_replace_final_preview(self):
        store_website_artifact(self.progress, self.workspace, "a" * 40)
        self.build.review = self.progress.state
        with patch("app.acceptance_preview.acceptance_ready", return_value=False):
            self.assertFalse(finish_acceptance(self.build, {"source_tree": "a" * 40}))
        root = artifact_directory(self.build.id)
        self.assertFalse((root.parent / "finale_vorschau").exists())
        with self.assertRaises(ValueError):
            finalize_website_artifact(self.build, {"source_tree": "b" * 40})
        finalize_website_artifact(self.build, {"source_tree": "a" * 40})
        candidate = root / "schleife_1" / "phase_3" / "website" / "index.html"
        candidate.write_text("Altered after proof")
        with self.assertRaises(ValueError):
            finalize_website_artifact(self.build, {"source_tree": "a" * 40})
        self.assertEqual((root.parent / "finale_vorschau" / "index.html").read_text(), "First website")

    def test_interrupted_generation_preserves_complete_partial_workspace(self):
        slug = database.session.query(Customer).one().slug
        origin = self.site.with_name(slug)
        self.site.rename(origin)
        with self.assertRaisesRegex(ValueError, "Own interrupted generation"), pipeline_workspace(self.progress, slug, origin, self.directory):
            raise ValueError("Own interrupted generation")
        path = artifact_directory(self.build.id) / "schleife_1" / "phase_3" / "website"
        self.assertEqual((path / "photo.png").read_bytes(), b"own-binary-image")

    def test_rendered_proof_image_is_saved_in_the_fifth_phase_with_its_result(self):
        content = b"Own captured browser image"
        digest = hashlib.sha256(content).hexdigest()
        self.progress.state["pipeline"]["phase"] = 4
        self.build.review = self.progress.state
        context = {"source_sha256": "a" * 64, "publication": {"commit": "b" * 40}, "source_page": 0, "width": 390, "target": {"path": "index.html"}}
        tile = {"top": 0, "image": {"sha256": digest, "bytes": len(content)}}
        store_presentation_image(self.build, context, tile, content)
        self.build.review = {**self.progress.state, "presentation": {"status": "PASSED"}}
        row = artifact_records("presentations", self.build.id)[0]
        self.assertEqual(row.screenshot, content)
        self.assertTrue(row._files["screenshot"]["file"].startswith("schleife_1/phase_5/"))
        result = artifact_directory(self.build.id) / "schleife_1" / "phase_5" / "ergebnis.json"
        self.assertEqual(json.loads(result.read_text())["presentation"]["status"], "PASSED")
