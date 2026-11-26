from functools import partial

from app.assessment_documents import assessment_document_policy
from app.database import database
from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_form_templates import form_plan_candidate
from app.rebuild_image_reading import read_original_image_words
from app.rebuild_original_materials import original_planning_materials
from app.rebuild_parallel_proposals import execute_rebuild_scope, prefetched_rebuild_proposal, prepare_parallel_proposal, run_rebuild_scopes
from app.rebuild_plan_assessment import assess_rebuild_proposal, assess_rebuild_review
from app.rebuild_plan_bound_schema import bound_schema_policy
from app.rebuild_plan_candidates import current_rebuild_summary, load_rebuild_candidate, rebuild_candidate_reference
from app.rebuild_plan_context import RebuildContexts
from app.rebuild_plan_instructions import rebuild_instructions, rebuild_review_instructions
from app.rebuild_plan_order import rebuild_scope_order, remember_verified_rebuild_plan
from app.rebuild_plan_refinement import refine_rebuild_record
from app.rebuild_plan_schema import rebuild_plan_schema, rebuild_review_schema
from app.rebuild_plan_storage import load_rebuild_record, rebuild_record, rebuild_record_summary, store_rebuild_record
from app.rebuild_plan_visuals import rebuild_visual_inputs
from app.rebuild_review_delivery import incomplete_reading_feedback
from app.rebuild_static_aliases import static_alias_planning_policy
from app.shared_file_materials import build_file_reviews
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable
from app.source_text_structure_storage import prepare_original_text_structure


def rebuild_planner_identity():
    return inventory_digest(
        {
            "policy": 1,
            "assessment_document_policy": assessment_document_policy,
            "bound_schema_policy": bound_schema_policy,
            "instructions": rebuild_instructions,
            "schema": rebuild_plan_schema(),
            "review": rebuild_review_instructions,
            "review_schema": rebuild_review_schema(),
        }
    )


def current_rebuild_contexts(review, catalogue, materials):
    contexts = RebuildContexts(review, catalogue, materials)
    contexts.identity["planner_sha256"] = rebuild_planner_identity()
    return contexts


def plan_rebuild_scope(progress, contexts, context, prior, state, key):
    page_index = context["page_index"]
    state["proposal_candidates"][key] = rebuild_candidate_reference(context)
    expected = current_rebuild_summary(progress.build_id, page_index, state["proposal_candidates"][key], state["pages"].get(key))
    record = load_rebuild_record(progress.build_id, context, expected)
    images = rebuild_visual_inputs(progress.build_id, context) if record is None or record["status"] != "READY" else ()
    image_evidence = {}
    if record is None:
        progress.verify()
        plan = load_rebuild_candidate(progress.build_id, context, prior) or form_plan_candidate(contexts, context)
        if plan is None:
            if future := prefetched_rebuild_proposal.get():
                plan, words = future.result()
                image_evidence = {"original_readings": words} if words else {}
            else:
                words = read_original_image_words(context, images)
                image_evidence = {"original_readings": words} if words else {}
                plan = assess_rebuild_proposal(context, images, **image_evidence)
        record = rebuild_record(plan, context)
        state["pages"][key] = store_rebuild_record(progress, context, record)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
    if record["review"] is None:
        progress.verify()
        independent = assess_rebuild_review(context, record["plan"], images, **image_evidence, **incomplete_reading_feedback(record))
        record = rebuild_record(record["plan"], context, independent, record.get("previous_attempts", ()))
        state["pages"][key] = store_rebuild_record(progress, context, record)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
    elif expected is None:
        state["pages"][key] = rebuild_record_summary(record, context)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
    if record["status"] == "BLOCKED" or record.get("previous_attempts") and record["review"] is None:
        record = refine_rebuild_record(progress, context, record, state, key, images)
    if record["status"] == "READY":
        remember_verified_rebuild_plan(contexts, context, record, progress.build_id)


def run_rebuild_plans(progress, workspace, components):
    prepare_original_text_structure(progress)
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    materials = original_planning_materials(progress, workspace, components, catalogue)
    prior = progress.state.get("rebuild_plan", {})
    alias_policy = static_alias_planning_policy(progress.state)
    contexts = current_rebuild_contexts({**progress.state, **alias_policy}, catalogue, materials)
    identity = {**contexts.identity, "materials_sha256": inventory_digest(materials)}
    compatible = all(prior.get(key) == value for key, value in identity.items())
    state = {
        **identity,
        "build_id": progress.build_id,
        "policy": 1,
        "status": "PLANNING",
        "pages": dict(prior.get("pages", {})) if compatible else {},
        "materials": materials,
        "component_registries": contexts.component_history.records,
        "pending_dependencies": [],
        "proposal_candidates": dict(prior.get("proposal_candidates", {})),
    }
    if compatible and prior.get("failed_attempts"):
        state["failed_attempts"] = dict(prior["failed_attempts"])
    state.update(
        projection=contexts.projection, projection_sha256=inventory_digest(contexts.projection), total_scopes=len(contexts.source["pages"]) + 1
    )
    progress.save("REBUILD_PLANNING", rebuild_plan=state, rebuild_plan_policy=1, **alias_policy)

    run_rebuild_scopes(
        contexts,
        rebuild_scope_order(contexts),
        partial(prepare_parallel_proposal, progress, contexts, prior, state, rebuild_visual_inputs),
        partial(execute_rebuild_scope, progress, contexts, prior, state, plan_rebuild_scope),
    )
    if not state.get("failed_attempts"):
        state.pop("failed_attempts", None)
    state["blocked_scopes"] = state["total_scopes"] - sum(entry["status"] == "READY" for entry in state["pages"].values())
    state["status"] = "BLOCKED" if state["blocked_scopes"] else "APPROVED"
    if state["blocked_scopes"]:
        reason = "Der Nachbauplan enthält noch nicht belegte Originalzustände oder Umsetzungen."
        failures = [f"Bereich {key}: {entry['validation_error']}" for key, entry in state.get("failed_attempts", {}).items()]
        blockers = [blocker["reason"] for entry in state["pages"].values() for blocker in entry["first_blockers"]]
        detail = (reason + " " + " ".join((failures + blockers)[:3]))[:2000]
        progress.save("SOURCE_REVIEW", rebuild_plan=state, source_review=detail, source_review_step="rebuild_plan")
        raise SourceFunctionUnavailable(reason)
    progress.save("REBUILD_PLAN_READY", rebuild_plan=state, source_review=None)
    return state


def prepare_rebuild_plans(progress, workspace, components):
    try:
        fingerprint = workspace.fingerprint() if workspace is not None else None
        with build_file_reviews(progress):
            result = run_rebuild_plans(progress, workspace, components)
        if workspace is not None and workspace.fingerprint() != fingerprint:
            raise ValueError("Die Nachbauplanung darf keine Website-Dateien erzeugen oder verändern")
        return result
    except (ValueError, TypeError, KeyError, OSError) as error:
        database.session.rollback()
        state = dict(progress.state.get("rebuild_plan", {}))
        if state:
            state["status"] = "BLOCKED"
        details = {"rebuild_plan": state} if state else {}
        progress.save("SOURCE_REVIEW", source_review=str(error)[:2000], source_review_step="rebuild_plan", **details)
        raise SourceFunctionUnavailable("Nachbauplan benötigt eine Klärung: " + str(error)) from error
