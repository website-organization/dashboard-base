import copy
from importlib import import_module
from unittest.mock import patch

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect

from app.agent_workspace import AgentWorkspace
from app.build_progress import BuildProgress
from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteRebuildPlan
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_plan_assessment import assess_rebuild_proposal
from app.rebuild_plan_context import RebuildContexts
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.rebuild_plan_protocol import assess_rebuild_plan_contract
from app.rebuild_source_projection import apply_original_projection
from app.source_audit_execution import prepare_original_audit
from app.source_preservation import SourceFunctionUnavailable
from integration.rebuild_plan_fixture import rebuild_proposal
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class RebuildPlanningCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, _, self.responses = original_audit_fixture(self)
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        proof = copy.deepcopy(original_audit_proof(self.progress, self.responses))
        publish_original_audit_proof(self.progress, self.responses, proof)
        prepare_original_audit(self.progress)
        self.catalogue = prepare_original_catalogue(self.progress)
        self.workspace = AgentWorkspace(self.directory / "workspace", "own-source")
        self.propose = patch("app.rebuild_plan_execution.assess_rebuild_proposal", side_effect=rebuild_proposal)
        self.proposals = self.propose.start()
        self.addCleanup(self.propose.stop)

    def test_incomplete_coverage_information_omission_and_foreign_original_identity_are_rejected(self):
        contexts = RebuildContexts(self.progress.state, self.catalogue)
        context = contexts.page(0)
        proposal = rebuild_proposal(context)
        proposal["groups"] = proposal["groups"][:-1]
        with self.assertRaisesRegex(ValueError, "aus"):
            assess_rebuild_plan_contract(proposal, context)
        proposal = rebuild_proposal(context)
        next(group for group in proposal["groups"] if group["kind"] == "TEXT")["action"] = "OMIT"
        with self.assertRaisesRegex(ValueError, "ersatzlos"):
            assess_rebuild_plan_contract(proposal, context)
        projection = copy.deepcopy(contexts.projection)
        projection["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Rohbestand"):
            apply_original_projection(self.progress.state["source"], projection)

    def test_rebuild_plan_migration_roundtrip_preserves_other_original_evidence_tables(self):
        migration = import_module("migrations.versions.rebuild_plans_46")
        WebsiteRebuildPlan.__table__.drop(bind=database.engine)
        with database.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            self.assertEqual(compare_metadata(MigrationContext.configure(connection), database.metadata), [])
            migration.downgrade()
            self.assertFalse(inspect(connection).has_table("website_rebuild_plans"))
            self.assertTrue(inspect(connection).has_table("website_original_catalogues"))
            migration.upgrade()

    def test_invalid_model_decisions_keep_the_candidate_and_exact_original_position_visible_after_restart(self):
        def answer(prompt, schema, images):
            proposal = rebuild_proposal(prompt["original"])
            for group in proposal["groups"]:
                if group["kind"] == "TEXT":
                    group["action"] = "OMIT"
            return proposal

        self.proposals.side_effect = assess_rebuild_proposal
        with patch("app.rebuild_plan_assessment.assess_source_functions", side_effect=answer), self.assertRaises(SourceFunctionUnavailable):
            prepare_rebuild_plans(self.progress, self.workspace, [])
        saved = BuildProgress({"build_id": self.build.id}).state
        failure = saved["rebuild_plan"]["failed_attempts"]["0"]
        self.assertEqual((saved["rebuild_plan"]["status"], failure["phase"], failure["page_index"]), ("BLOCKED", "PROPOSAL", 0))
        self.assertIn("(TEXT, OMIT)", failure["validation_error"])
        self.assertIn('"action":"OMIT"', failure["candidate_json"])
        self.assertEqual(saved["rebuild_plan"]["pending_dependencies"], [{"page_index": None, "waiting_for_pages": [0]}])
        self.proposals.side_effect = rebuild_proposal
        result = prepare_rebuild_plans(BuildProgress({"build_id": self.build.id}), self.workspace, [])
        self.assertEqual(result["status"], "PLANNED")
        self.assertNotIn("failed_attempts", result)
