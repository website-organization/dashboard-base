import hashlib
import json
import sys
from copy import deepcopy
from unittest.mock import patch

from app.agent_assessment import assess_source_functions
from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteOriginalView, WebsiteSourceResource
from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_plan_assessment import assess_rebuild_proposal
from app.rebuild_plan_context import RebuildContexts
from app.rebuild_plan_materials import scope_rebuild_materials
from app.rebuild_plan_resources import rebuild_resource_texts
from app.rebuild_plan_visuals import rebuild_visual_inputs, rebuild_visual_metadata
from app.source_audit_execution import prepare_original_audit
from app.source_function_inventory import inventory_digest
from app.source_resource_storage import store_original_resource
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class RebuildEvidenceInputCases(IntegrationCase):
    def test_dynamic_page_feasibility_receives_actual_components_instead_of_only_unreadable_hashes(self):
        components = [{"path": "shared/panorama.ts", "content": "export const ownEvidence = 'complete original scene binding';"}]
        materials = {
            "components": components,
            "original_views": {},
            "original_resource_texts": [],
            "panoramas": [{"source_page": 1, "module": "own-tour.ts"}],
            "catalogs": [],
            "media": [],
            "form_backend": None,
        }
        original = {"media": [], "interactive_elements": [], "links": []}
        selected = scope_rebuild_materials(materials, original, 1)
        self.assertEqual(selected["components"], components)
        self.assertIn("SHARED_PANORAMA", selected["available_methods"])
        other = scope_rebuild_materials(materials, original, 0)
        self.assertEqual(other["components"], [{"path": components[0]["path"], "sha256": inventory_digest(components[0])}])
        self.assertEqual(materials["components"], components)

    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, _, responses = original_audit_fixture(self)
        content = 'p::before { content: "Ursprüngliche Zusatzinformation"; }'.encode()
        url = self.progress.state["source"]["source_url"] + "original.css"
        identity = {"url": url, "final_url": url, "sha256": hashlib.sha256(content).hexdigest()}
        entry = {**identity, "key": inventory_digest(identity), "bytes": len(content), "content_type": "text/css; charset=utf-8"}
        store_original_resource(self.build.id, inventory_digest(self.progress.state["source"]), entry, content)
        database.session.commit()
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        proof = original_audit_proof(self.progress, responses)
        for view in proof["views"]:
            view["requests"].append({"url": url, "method": "GET", "status": "ARCHIVED", "sha256": entry["sha256"]})
        publish_original_audit_proof(self.progress, responses, proof)
        prepare_original_audit(self.progress)
        self.catalogue = prepare_original_catalogue(self.progress)

    def test_planning_receives_exact_current_original_pixels_and_complete_stylesheet_text(self):
        metadata = rebuild_visual_metadata(self.progress.state, self.build.id)
        context = {"page_index": 0, "source_sha256": inventory_digest(self.progress.state["source"]), "visual_evidence": metadata["0"]}
        images = rebuild_visual_inputs(self.build.id, context)
        self.assertEqual([hashlib.sha256(image).hexdigest() for image in images], [item["sha256"] for item in metadata["0"]])
        resources = rebuild_resource_texts(self.progress.state, self.build.id, self.catalogue)
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources[0]["pages"], [0])
        self.assertIn("Ursprüngliche Zusatzinformation", resources[0]["text"])
        with patch("app.rebuild_plan_assessment.assess_source_functions") as model, self.assertRaisesRegex(ValueError, "Originalbildreferenzen"):
            assess_rebuild_proposal(context, [])
        model.assert_not_called()
        row = database.session.query(WebsiteOriginalView).filter_by(width=390).one()
        row.screenshot = b"changed original pixels"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "verändert"):
            rebuild_visual_inputs(self.build.id, context)

    def test_changed_stylesheet_or_foreign_catalogue_cannot_supply_planning_information(self):
        foreign = {**self.catalogue, "items": [item for item in self.catalogue["items"] if item["kind"] != "ARCHIVED_RESPONSE"]}
        with self.assertRaisesRegex(ValueError, "Originalpositionsbestand"):
            rebuild_resource_texts(self.progress.state, self.build.id, foreign)
        row = database.session.query(WebsiteSourceResource).filter_by(content_type="text/css; charset=utf-8").one()
        row.content = b"changed stylesheet"
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "verändert"):
            rebuild_resource_texts(self.progress.state, self.build.id, self.catalogue)

    def test_parent_planning_contains_all_direct_embedded_original_positions_without_recursive_cycles(self):
        review = deepcopy(self.progress.state)
        page = deepcopy(review["source"]["pages"][0])
        page["url"] += "embedded.html"
        review["source"]["pages"].append(page)
        original = review["source"]["pages"][0]
        original["interactive_elements"].append({"tag": "iframe", "attributes": {"src": page["url"]}, "text": "", "parent": None})
        builder = OriginalCatalogue()
        builder.source_inventory(review["source"])
        for index, entry in enumerate(review["source"]["pages"]):
            builder.source_page(entry, index)
        catalogue = {**builder.result(), "source_sha256": inventory_digest(review["source"])}
        catalogue.update(audit_sha256=inventory_digest(review["original_audit"]), limitations=[])
        contexts = RebuildContexts(review, catalogue)
        parent = contexts.page(0)
        child = parent["embedded_original_evidence"][0]
        self.assertEqual(child["page_index"], 1)
        self.assertEqual(child["required_positions"], len(contexts.positions[1]))
        self.assertEqual(child["embedded_original_evidence"], [])
        self.assertIn("LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE", parent["available_methods"])
        self.assertEqual(json.dumps(parent), json.dumps(contexts.page(0)))

    def test_actual_assessment_transport_passes_verified_private_image_files_and_removes_them_afterward(self):
        rows = database.session.query(WebsiteOriginalView).order_by(WebsiteOriginalView.width.desc()).all()
        images = [row.screenshot for row in rows]
        self.application.config.update(CODEX_BINARY=sys.executable, CODEX_TIMEOUT=15, WEBSITE_RUNNER_DIRECTORY=str(self.directory))
        program = (
            "import hashlib,json,pathlib,sys;payload=json.load(sys.stdin);files=[pathlib.Path(value) for value in sys.argv[2:]];"
            "result={'hashes':[hashlib.sha256(path.read_bytes()).hexdigest() for path in files],"
            "'modes':[path.stat().st_mode & 511 for path in files],'characters':len(payload['own_fixture'])};"
            "pathlib.Path(sys.argv[1]).write_text(json.dumps(result))"
        )
        paths = []

        def command(binary, workspace, schema, output, references):
            paths.extend(references)
            return [sys.executable, "-c", program, str(output), *map(str, references)]

        with patch("app.agent_assessment.codex_command", side_effect=command):
            result = assess_source_functions({"own_fixture": "ä" * 180000}, {"type": "object"}, images)
        self.assertEqual(result["hashes"], [row.screenshot_sha256 for row in rows])
        self.assertEqual(result["modes"], [0o600, 0o600])
        self.assertEqual(result["characters"], 180000)
        self.assertTrue(paths)
        self.assertTrue(all(not path.exists() for path in paths))
