from copy import deepcopy
from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.database import database
from app.job_build_progress import step_counts
from app.job_deferred import JobDeferred
from app.models import WebsiteRebuildPlan
from app.original_catalogue_storage import prepare_original_catalogue
from app.rebuild_plan_candidates import current_rebuild_summary, load_rebuild_candidate, rebuild_candidate_reference
from app.rebuild_plan_execution import current_rebuild_contexts
from app.rebuild_plan_storage import rebuild_record, store_rebuild_record
from app.source_audit_execution import prepare_original_audit
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class RebuildCandidateCases(IntegrationCase):
    def test_bound_plan_candidate_requires_its_current_local_implementation(self):
        context = current_rebuild_contexts(self.progress.state, self.catalogue, None).page(0)
        method = {"location_collections": [{"module": "locations/collection.ts"}]}
        relevant = {"path": "shared/location-collection.ts", "content": "export const scale = true;"}
        other = {"path": "shared/catalog.ts", "sha256": "a" * 64, "evidence_sha256": "b" * 64}

        def identity(items):
            return rebuild_candidate_reference({**context, "prepared_materials": {**method, "components": items}})["original_identity"]

        first = identity([relevant, other])
        self.assertNotEqual(first, identity([{**relevant, "content": "export const scale = false;"}, other]))
        self.assertEqual(first, identity([relevant, {**other, "sha256": "c" * 64}]))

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
        publish_original_audit_proof(self.progress, self.responses, original_audit_proof(self.progress, self.responses))
        prepare_original_audit(self.progress)
        self.catalogue = prepare_original_catalogue(self.progress)
        self.workspace = AgentWorkspace(self.directory / "workspace", "own-source")

    def test_new_original_entry_routes_require_a_fresh_proposal_and_preserve_the_earlier_blockers(self):
        context = current_rebuild_contexts(self.progress.state, self.catalogue, None).page(0)
        plan = rebuild_proposal(context)
        plan["blockers"] = [{"subject": "Funktion", "reason": "Früheres Modul ungeprüft", "next_action": "Aktuellen Modulstand prüfen"}]
        record = rebuild_record(plan, context, rebuild_review())
        store_rebuild_record(self.progress, context, record)
        database.session.commit()
        previous = {"proposal_candidates": {"0": rebuild_candidate_reference(context)}}
        self.assertEqual(load_rebuild_candidate(self.build.id, context, previous), plan)
        self.assertIsNone(load_rebuild_candidate(self.build.id, {**context, "static_alias_entries": {"canonical_file": "index.html"}}, previous))
        self.assertEqual(database.session.query(WebsiteRebuildPlan).one().record, record)

    def test_changed_original_identity_foreign_build_and_changed_stored_proposal_cannot_be_reused(self):
        context = current_rebuild_contexts(self.progress.state, self.catalogue, None).page(0)
        record = rebuild_record(rebuild_proposal(context), context)
        store_rebuild_record(self.progress, context, record)
        database.session.commit()
        previous = {"proposal_candidates": {"0": rebuild_candidate_reference(context)}}
        for field in ["source_sha256", "coverage_sha256", "text_delivery", "linked_booklets", "linked_model_viewers", "verified_image_recoveries"]:
            with self.subTest(field=field):
                self.assertIsNone(load_rebuild_candidate(self.build.id, {**context, field: "changed"}, previous))
        with self.assertRaisesRegex(ValueError, "fehlt"):
            load_rebuild_candidate(self.build.id + 1, context, previous)
        row = database.session.query(WebsiteRebuildPlan).one()
        changed = deepcopy(row.record)
        changed["plan"]["overview"] = "Unrecorded change"
        row.record = changed
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "verändert"):
            load_rebuild_candidate(self.build.id, context, previous)

    def test_prior_blocked_proposal_retains_its_blockers_and_cannot_transfer_approval(self):
        context = current_rebuild_contexts(self.progress.state, self.catalogue, None).page(0)
        plan = rebuild_proposal(context)
        plan["blockers"] = [{"subject": "own-image", "reason": "Original image evidence missing", "next_action": "Provide own image evidence"}]
        original = rebuild_record(plan, context, rebuild_review())
        self.assertEqual(original["status"], "BLOCKED")
        counts = step_counts({"rebuild_plan": {"pages": {"0": original}, "total_scopes": 2, "pending_dependencies": [{"page_index": None}]}})
        self.assertEqual(counts["rebuild_plan"][:2], (0, 2))
        self.assertIn("1 ungeklärt · 1 abhängig von Teilplänen", counts["rebuild_plan"][2])
        store_rebuild_record(self.progress, context, original)
        database.session.commit()
        previous = {"proposal_candidates": {"0": rebuild_candidate_reference(context)}}
        current = {**context, "prepared_materials": {"new_own_image_evidence": "present"}}
        candidate = load_rebuild_candidate(self.build.id, current, previous)
        rebuilt = rebuild_record(candidate, current)
        self.assertEqual((rebuilt["status"], rebuilt["review"]), ("PROPOSED", None))
        self.assertEqual(candidate["blockers"], plan["blockers"])
        candidate["blockers"].clear()
        self.assertEqual(database.session.query(WebsiteRebuildPlan).one().record, original)

    def test_changed_context_requires_an_intact_previous_receipt_from_the_same_build_and_page(self):
        context = current_rebuild_contexts(self.progress.state, self.catalogue, None).page(0)
        record = rebuild_record(rebuild_proposal(context), context, rebuild_review())
        summary = store_rebuild_record(self.progress, context, record)
        database.session.commit()
        changed = rebuild_candidate_reference({**context, "scope_policy_sha256": "b" * 64})
        self.assertIsNone(current_rebuild_summary(self.build.id, 0, changed, summary))
        cases = [(self.build.id + 1, 0, summary), (self.build.id, 1, summary), (self.build.id, 0, {**summary, "record_sha256": ""})]
        for build_id, index, receipt in cases:
            with self.subTest(build_id=build_id, index=index, receipt=receipt), self.assertRaisesRegex(ValueError, "fehlt oder wurde verändert"):
                current_rebuild_summary(build_id, index, changed, receipt)
