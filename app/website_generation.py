from datetime import UTC, datetime

from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_static import check_built_sources
from app.agent_apply import apply_agent_response
from app.agent_generation import requested_changes
from app.agent_workspace import agent_workspace
from app.failed_pipeline_round import retry_round_state, review_failed_round
from app.generation_batches import generate_batches
from app.generation_downloads import generation_downloads
from app.generation_scope import pending_generation
from app.media_cache import restore_cached_media
from app.pipeline_round_actions import finish_pipeline_phase, record_round_finding, round_failures, run_round_action
from app.repository_publish import WebsiteRepositoryConflict
from app.source_brief import compact_source, expanded_source, repair_source
from app.source_capture_build import prepare_source_capture
from app.source_catalog_preparation import prepare_catalog_bindings
from app.source_generation_hints import generation_text_hints
from app.source_interaction_preparation import prepare_interaction_bindings
from app.source_link_cleanup import prepare_source_links
from app.source_map_preparation import prepare_map_bindings
from app.source_panorama_preparation import prepare_panorama_bindings
from app.source_process import collect_public_source as collect_source
from app.source_routes import page_routes
from app.website_form_transfer import transferred_source
from app.website_pipeline_preparation import prepare_pipeline_round
from app.website_pipeline_state import next_pipeline_round, pipeline_phase
from app.website_pipeline_unavailable import pipeline_provider_guard
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


def request_generation(progress, workspace, feedback=None):
    progress.verify()
    if pending_generation(progress.state):
        generate_batches(progress, workspace, saved_response, feedback)
        return
    source = transferred_source(progress)
    brief = {
        **progress.brief,
        "page_routes": page_routes(progress.state["source"]),
        "media_plan": progress.state.get("media_plan", []),
        "media_library": progress.state.get("media_library", []),
        "source_downloads": generation_downloads(progress.state),
        "text_section_policy": progress.state.get("text_section_policy"),
    }
    if feedback:
        source = repair_source(source, feedback, progress.state.get("media_plan", []), progress.state)
        brief["validation_feedback"] = feedback
        brief["task"] = "Behebe die gemeldeten Prüfungsfehler ausschließlich in den zugeordneten Website-Dateien. Erhalte Texte und Funktionen."
    source = expanded_source(source)
    pages = [generation_text_hints(progress.state, page, page.get("source_page_index", index)) for index, page in enumerate(source["pages"])]
    brief["original_website"] = compact_source({**source, "pages": pages})
    response = requested_changes(progress, workspace, brief, feedback)
    plan = apply_repair_response(progress, workspace, response)
    progress.save(
        "GENERATED",
        response=saved_response(workspace, progress.state["base_names"]),
        media_plan=plan,
        feedback=None,
        validation_error=None,
        generated_at=datetime.now(UTC).isoformat(),
    )


def apply_repair_response(progress, workspace, response):
    previous = {entry["path"]: entry for entry in progress.state.get("media_plan", [])}
    deleted = set(response["delete"])
    existing = set(workspace.inventory())
    pending = deleted & set(previous) - existing
    incoming = {**response, "delete": [path for path in response["delete"] if path not in pending]}
    plan = apply_agent_response(workspace, progress.state["source"], incoming)
    retained = {path: entry for path, entry in previous.items() if path not in deleted}
    retained.update({entry["path"]: entry for entry in plan})
    return list(retained.values())


def generate_website(progress, repository, directory):
    if progress.brief.get("update_request_id"):
        from app.update_generation import generate_update

        return generate_update(progress, repository, directory)
    with (
        pipeline_provider_guard(progress),
        agent_workspace(progress.brief["slug"], repository.site if repository.site.exists() else None, directory=directory) as workspace,
    ):
        fingerprint = workspace.fingerprint()
        if progress.state.get("base_fingerprint") not in {None, fingerprint}:
            raise WebsiteRepositoryConflict("Website-Quelle hat sich seit dem gespeicherten Build geändert")
        pipeline_phase(progress, 0)
        if "base_names" not in progress.state:
            progress.save(progress.state["stage"], base_names=list(workspace.inventory()))
        if "source_function_policy" not in progress.state:
            progress.save(progress.state["stage"], source_function_policy=1)
        if "response" in progress.state:
            workspace.apply(progress.state["response"])
            restore_cached_media(progress, workspace)
        while True:
            try:

                def capture():
                    return prepare_source_capture(progress, workspace, repository, directory, collect_source)

                available = prepare_pipeline_round(progress, workspace, repository, capture if "original_snapshot" not in progress.state else None)
                if not available:
                    prepare_release_plan(progress, repository, workspace)
                    check_built_sources(progress, workspace, repository)
                    raise SiteValidationError({"step": "capture", "issues": [{"path": "Website", "code": "source-missing"}]})
                if "response" not in progress.state or progress.state.get("feedback") or pending_generation(progress.state):
                    repository.prepare()
                    run_round_action(progress, 2, "generation", lambda: request_generation(progress, workspace, progress.state.get("feedback")))
                actions = {
                    "panorama_bindings": lambda: prepare_panorama_bindings(progress, workspace, repository),
                    "catalog_bindings": lambda: prepare_catalog_bindings(progress, workspace, repository),
                    "map_bindings": lambda: prepare_map_bindings(progress, workspace, repository),
                    "interaction_bindings": lambda: prepare_interaction_bindings(progress, workspace, repository),
                    "source_links": lambda: prepare_source_links(progress, workspace, saved_response),
                }
                for name, action in actions.items():
                    run_round_action(progress, 2, name, action)
                finish_pipeline_phase(progress, 2)
                repository.receive(workspace)
                prepare_release_plan(progress, repository, workspace)
                checks = check_built_sources(progress, workspace, repository)
                progress.save("SOURCE_CHECKS_READY")
            except round_failures as error:
                feedback = record_round_finding(progress, progress.state["pipeline"]["phase"], "round_execution", error)
                feedback = review_failed_round(progress, workspace, repository, feedback)
                pipeline = next_pipeline_round(progress.state, feedback)
                progress.save("REPAIR_PENDING", feedback=feedback, validation_error=feedback, pipeline=pipeline, **retry_round_state())
                continue
            progress.save("PREPARED", checks=checks)
            return
