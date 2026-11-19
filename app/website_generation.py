from datetime import UTC, datetime

from app.agent_apply import apply_agent_response
from app.agent_generation import requested_changes
from app.agent_workspace import agent_workspace
from app.function_download_files import function_download_files
from app.generation_batches import generate_batches
from app.generation_downloads import generation_downloads
from app.generation_scope import pending_generation
from app.media_cache import cached_resource_bindings, media_assets, restore_cached_media
from app.media_references import check_media_references
from app.repository_publish import WebsiteRepositoryConflict
from app.source_brief import compact_source, expanded_source, repair_source
from app.source_function_components import shared_function_components
from app.source_function_plan import prepare_source_function_plans
from app.source_generation_hints import generation_text_hints
from app.source_initial_media import prepare_initial_media
from app.source_link_cleanup import prepare_source_links
from app.source_panorama_preparation import prepare_panorama_bindings
from app.source_preservation import SourceFunctionUnavailable, check_source_functions, check_source_preservation
from app.source_process import collect_public_source as collect_source
from app.source_routes import page_routes
from app.website_form_inheritance import inherit_form_backend
from app.website_form_transfer import transferred_source
from app.website_format import format_website
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


def request_generation(progress, workspace, feedback=None):
    progress.verify()
    if pending_generation(progress.state):
        generate_batches(progress, workspace, saved_response, feedback)
        return
    brief = {
        **progress.brief,
        "original_website": compact_source(transferred_source(progress)),
        "page_routes": page_routes(progress.state["source"]),
        "media_plan": progress.state.get("media_plan", []),
        "media_library": progress.state.get("media_library", []),
        "source_downloads": generation_downloads(progress.state),
        "text_section_policy": progress.state.get("text_section_policy"),
    }
    if feedback:
        brief["original_website"] = repair_source(transferred_source(progress), feedback, progress.state.get("media_plan", []))
        brief["validation_feedback"] = feedback
        brief["task"] = "Behebe die gemeldeten Prüfungsfehler ausschließlich in den zugeordneten Website-Dateien. Erhalte Texte und Funktionen."
    original = expanded_source(brief["original_website"])
    pages = [generation_text_hints(progress.state, page, page.get("source_page_index", index)) for index, page in enumerate(original["pages"])]
    brief["original_website"] = compact_source({**original, "pages": pages})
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
    with agent_workspace(progress.brief["slug"], repository.site if repository.site.exists() else None, directory=directory) as workspace:
        fingerprint = workspace.fingerprint()
        if progress.state.get("base_fingerprint") not in {None, fingerprint}:
            raise WebsiteRepositoryConflict("Website-Quelle hat sich seit dem gespeicherten Build geändert")
        if "source" not in progress.state:
            progress.verify()
            progress.save("SOURCE_CAPTURE")
            original = collect_source(progress.brief["source_url"])
            progress.save(
                "SOURCE_READY",
                source=original,
                base_fingerprint=fingerprint,
                base_sha=repository.git("rev-parse", "HEAD"),
                base_names=list(workspace.inventory()),
                generation_strategy="SOURCE_REFERENCES",
                generation_batch_policy=2,
                text_section_policy=2,
                generation_next_page=0,
            )
        elif "base_names" not in progress.state:
            progress.save(progress.state["stage"], base_names=list(workspace.inventory()))
        if "source_function_policy" not in progress.state:
            progress.save(progress.state["stage"], source_function_policy=1)
        inherit_form_backend(progress)
        try:
            check_source_functions(transferred_source(progress))
        except SourceFunctionUnavailable:
            progress.save("SOURCE_REVIEW", source_review="original-form-requires-server-or-session")
            raise
        prepare_initial_media(progress, workspace)
        if "response" in progress.state:
            workspace.apply(progress.state["response"])
            restore_cached_media(progress, workspace)
        prepared = False
        while True:
            try:
                if "response" not in progress.state or progress.state.get("feedback") or progress.state["stage"] == "GENERATING":
                    repository.prepare()
                    request_generation(progress, workspace, progress.state.get("feedback"))
                prepare_panorama_bindings(progress, workspace)
                prepare_source_links(progress, workspace, saved_response)
                media_checks = media_assets(progress, workspace)
                media_checks.update(check_media_references(workspace))
                repository.receive(workspace)
                if not prepared:
                    repository.prepare()
                    prepared = True
                progress.save("FORMATTING")
                formatting = format_website(repository, workspace)
                progress.save("FORMATTED", response=saved_response(workspace, progress.state["base_names"]), formatting=formatting)
                function_download_files(progress.state, workspace)
                progress.save("SOURCE_CHECKS")
                content_checks = check_source_preservation(workspace, transferred_source(progress), cached_resource_bindings(progress))
                checks = repository.check_lint()
                progress.save("SOURCE_CHECKS_READY")
            except SiteValidationError as error:
                if progress.state.get("repair_round", 0) >= 2:
                    progress.save("VALIDATION_FAILED", validation_error=error.feedback)
                    raise
                progress.save("REPAIR_PENDING", feedback=error.feedback, validation_error=error.feedback)
                continue
            checks["formatting"] = "PASSED"
            checks.update(content_checks)
            checks.update(media_checks)
            progress.save("FUNCTIONS_PLANNING")
            prepare_source_function_plans(progress, workspace, shared_function_components(repository.root))
            progress.save("PREPARED", checks=checks)
            return
