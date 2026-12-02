from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar

from flask import current_app

from app.pipeline_round_actions import record_round_finding, round_failures
from app.rebuild_global_documents import planning_evidence_prompt
from app.rebuild_plan_assessment import assess_rebuild_proposal
from app.rebuild_plan_errors import InvalidRebuildAssessment
from app.rebuild_plan_order import required_rebuild_pages
from app.rebuild_plan_storage import load_rebuild_record
from app.rebuild_scope_progress import scope_tracker, tracked_scope

prefetched_rebuild_proposal = ContextVar("prefetched_rebuild_proposal", default=None)


def generate_rebuild_proposal(context, images, evidence=None):
    return assess_rebuild_proposal(context, images, evidence=evidence)


def propose_in_application(application, context, images, evidence, tracker):
    with application.app_context(), tracker.bound():
        return generate_rebuild_proposal(context, images, evidence)


def prepare_parallel_proposal(progress, contexts, prior, state, load_images, page_index):
    if contexts.review.get("pipeline", {}).get("policy", 1) >= 2:
        return None
    key = str(page_index)
    if page_index is None or key in prior.get("proposal_candidates", {}) or key in state["pages"]:
        return None
    if any(index not in contexts.verified_plans for index in required_rebuild_pages(contexts, page_index)):
        return None
    context = contexts.page(page_index)
    if context["prepared_materials"].get("preview_form_service") or load_rebuild_record(progress.build_id, context) is not None:
        return None
    progress.verify()
    return context, load_images(progress.build_id, context), scope_tracker(progress, page_index)


def ready_rebuild_waves(contexts, order, width):
    pending = dict.fromkeys(order)
    dependencies = {}
    for page in pending:
        try:
            dependencies[page] = set(required_rebuild_pages(contexts, page))
        except ValueError:
            dependencies[page] = {page}
    while pending:
        wave = [page for page in pending if dependencies[page].isdisjoint(pending)][:width]
        if not wave:
            wave = list(pending)[:width]
        for page in wave:
            del pending[page]
        yield wave


@contextmanager
def prefetched_proposal(future):
    token = prefetched_rebuild_proposal.set(future)
    try:
        yield
    finally:
        prefetched_rebuild_proposal.reset(token)


def execute_rebuild_scope(progress, contexts, prior, state, assess_scope, page_index, prepared=None):
    with tracked_scope(progress, page_index, state, prepared):
        execute_tracked_scope(progress, contexts, prior, state, assess_scope, page_index, prepared)


def execute_tracked_scope(progress, contexts, prior, state, assess_scope, page_index, prepared=None):
    key = "global" if page_index is None else str(page_index)
    context = {"page_index": page_index, "source_sha256": state["source_sha256"]}
    try:
        missing = [index for index in required_rebuild_pages(contexts, page_index) if index not in contexts.verified_plans]
    except round_failures as error:
        record_round_finding(progress, 1, "rebuild_scope_" + key, error)
        state["pages"].pop(key, None)
        state.setdefault("failed_attempts", {})[key] = InvalidRebuildAssessment(error, context, None, "dependencies").details
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
        return
    if missing:
        state.get("failed_attempts", {}).pop(key, None)
        state["pages"].pop(key, None)
        state["pending_dependencies"].append({"page_index": page_index, "waiting_for_pages": missing})
        progress.save("REBUILD_PLANNING", rebuild_plan=state)
        return
    try:
        context = prepared[0] if prepared is not None else contexts.page(page_index)
        assess_scope(progress, contexts, context, prior, state, key)
        state.get("failed_attempts", {}).pop(key, None)
    except InvalidRebuildAssessment as error:
        state.setdefault("failed_attempts", {})[key] = error.details
        current = state["pages"].get(key, {})
        if current.get("input_sha256") != error.details["input_sha256"]:
            state["pages"].pop(key, None)
            state["proposal_candidates"].pop(key, None)
        progress.save("REBUILD_PLANNING", rebuild_plan=state)

    except round_failures as error:
        record_round_finding(progress, 1, "rebuild_scope_" + key, error)
        state["pages"].pop(key, None)
        state.setdefault("failed_attempts", {})[key] = InvalidRebuildAssessment(error, context, None, "planning").details
        progress.save("REBUILD_PLANNING", rebuild_plan=state)


def run_rebuild_scopes(contexts, order, prepare, execute):
    width = max(1, min(4, int(current_app.config.get("REBUILD_PLAN_WORKERS", 1))))
    if width == 1:
        for page_index in order:
            execute(page_index)
        return
    application = current_app._get_current_object()
    with ThreadPoolExecutor(max_workers=width, thread_name_prefix="rebuild-proposal") as workers:
        for wave in ready_rebuild_waves(contexts, order, width):
            inputs, proposals = {}, {}
            for page in wave:
                try:
                    prepared = prepare(page) if len(wave) > 1 else None
                    if prepared:
                        context, images, tracker = prepared
                        evidence = planning_evidence_prompt(context)
                        proposals[page] = workers.submit(propose_in_application, application, context, images, evidence, tracker)
                        inputs[page] = prepared
                except round_failures:
                    inputs[page] = None
            for page in wave:
                with prefetched_proposal(proposals.get(page)):
                    execute(page, inputs.get(page))
