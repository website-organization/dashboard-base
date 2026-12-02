from datetime import UTC, datetime

from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_static import check_built_sources
from app.agent_apply import apply_agent_response
from app.agent_generation import requested_changes
from app.build_website_artifacts import pipeline_workspace
from app.generation_batches import generate_batches
from app.generation_downloads import generation_downloads
from app.generation_scope import pending_generation
from app.pipeline_repository_baseline import remember_repository_baseline, repository_baseline_matches
from app.pipeline_round_actions import record_round_action
from app.pipeline_workspace_resume import restore_pipeline_workspace
from app.repository_publish import WebsiteRepositoryConflict
from app.source_brief import compact_source, expanded_source, repair_source
from app.source_capture_build import prepare_source_capture
from app.source_generation_hints import generation_text_hints
from app.source_process import collect_public_source as collect_source
from app.source_routes import page_routes
from app.technical_cleanup import ensure_technical_cleanup
from app.technical_cleanup_gate import technical_plan_matches
from app.website_form_transfer import transferred_source
from app.website_pipeline_implementation import implement_initial_website
from app.website_pipeline_phases import phase_position
from app.website_pipeline_preparation import begin_pipeline_round, prepare_pipeline_round
from app.website_snapshot import saved_response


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


def apply_repair_response(progress, workspace, response, source=None):
    previous = {entry["path"]: entry for entry in progress.state.get("media_plan", [])}
    deleted = set(response["delete"])
    existing = set(workspace.inventory())
    pending = deleted & set(previous) - existing
    incoming = {**response, "delete": [path for path in response["delete"] if path not in pending]}
    plan = apply_agent_response(workspace, source or progress.state["source"], incoming)
    retained = {path: entry for path, entry in previous.items() if path not in deleted}
    retained.update({entry["path"]: entry for entry in plan})
    return list(retained.values())


def generate_website(progress, repository, directory):
    if progress.brief.get("update_request_id"):
        from app.update_generation import generate_update

        return generate_update(progress, repository, directory)
    with pipeline_workspace(
        progress, progress.brief["slug"], repository.site if repository.site.exists() else None, directory=directory
    ) as workspace:
        if not repository_baseline_matches(progress, repository, workspace):
            raise WebsiteRepositoryConflict("Website-Quelle hat sich seit dem gespeicherten Build geändert")
        remember_repository_baseline(progress, repository)
        begin_pipeline_round(progress)
        if "base_names" not in progress.state:
            progress.save(progress.state["stage"], base_names=list(workspace.inventory()))
        if "source_function_policy" not in progress.state:
            progress.save(progress.state["stage"], source_function_policy=1)
        phase = progress.state["pipeline"]["phase"]
        position = phase_position(progress.state["pipeline"])
        restore_pipeline_workspace(progress, workspace, repository)

        def capture():
            return prepare_source_capture(progress, workspace, repository, directory, collect_source)

        pending_capture = "original_snapshot" not in progress.state or bool(progress.state.get("source", {}).get("capture_pending"))
        if phase == 0 and not pending_capture:
            record_round_action(progress, 0, "source_capture", "REUSED", reused=True)
        available = (
            prepare_pipeline_round(progress, workspace, repository, capture if pending_capture else None)
            if position <= phase_position(progress.state["pipeline"], 2)
            else False
        )
        if available:
            implement_initial_website(
                progress, workspace, repository, lambda: request_generation(progress, workspace, progress.state.get("feedback"))
            )
        cleaned = ensure_technical_cleanup(progress, repository, workspace)
        if cleaned or position <= phase_position(progress.state["pipeline"], 3) or not technical_plan_matches(progress, workspace):
            prepare_release_plan(progress, repository, workspace)
        checks = check_built_sources(progress, workspace, repository)
        progress.save("PREPARED", checks=checks)
