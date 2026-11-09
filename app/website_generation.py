from datetime import UTC, datetime

from flask import current_app

from app.agent_cli import generate_changes
from app.agent_files import change_set
from app.agent_media import source_media_plan
from app.agent_workspace import agent_workspace
from app.media_cache import media_assets, restore_cached_media
from app.media_references import check_media_references
from app.repository_publish import WebsiteRepositoryConflict
from app.source_preservation import SourceFunctionUnavailable, check_source_functions, check_source_preservation
from app.source_process import collect_public_source as collect_source
from app.source_routes import page_routes
from app.website_format import format_website
from app.website_validation import SiteValidationError


def saved_response(workspace, original_names):
    files = workspace.files()
    response = {
        "files": [{"path": entry["path"], "content": entry["content"]} for entry in workspace.snapshot() if "content" in entry],
        "delete": sorted(set(original_names) - set(files)),
    }
    change_set(response)
    return response


def request_generation(progress, workspace, feedback=None):
    progress.verify()
    brief = {
        **progress.brief,
        "original_website": progress.state["source"],
        "page_routes": page_routes(progress.state["source"]),
        "media_plan": progress.state.get("media_plan", []),
    }
    if feedback:
        brief["validation_feedback"] = feedback
        brief["task"] = "Behebe die gemeldeten Prüfungsfehler ausschließlich in den zugeordneten Website-Dateien. Erhalte Texte und Funktionen."
    response = generate_changes(
        workspace,
        brief,
        binary=current_app.config["CODEX_BINARY"],
        authentication_directory=current_app.config.get("CODEX_HOME"),
        timeout=current_app.config["CODEX_TIMEOUT"],
    )
    plan = response.pop("media", [])
    plan = source_media_plan(plan, progress.state["source"], response)
    workspace.apply(response)
    progress.save(
        "GENERATED",
        response=saved_response(workspace, progress.state["base_names"]),
        media_plan=plan,
        repair_round=progress.state.get("repair_round", 0) + bool(feedback),
        feedback=None,
        validation_error=None,
        generated_at=datetime.now(UTC).isoformat(),
    )


def generate_website(progress, repository, directory):
    if progress.brief.get("update_request_id"):
        from app.update_generation import generate_update

        return generate_update(progress, repository, directory)
    source = repository.site if repository.site.exists() else None
    with agent_workspace(progress.brief["slug"], source, directory=directory) as workspace:
        fingerprint = workspace.fingerprint()
        if progress.state.get("base_fingerprint") not in {None, fingerprint}:
            raise WebsiteRepositoryConflict("Website-Quelle hat sich seit dem gespeicherten Build geändert")
        if "source" not in progress.state:
            progress.verify()
            original = collect_source(progress.brief["source_url"])
            progress.save(
                "SOURCE_READY",
                source=original,
                base_fingerprint=fingerprint,
                base_sha=repository.git("rev-parse", "HEAD"),
                base_names=list(workspace.files()),
            )
        elif "base_names" not in progress.state:
            progress.save(progress.state["stage"], base_names=list(workspace.files()))
        try:
            check_source_functions(progress.state["source"])
        except SourceFunctionUnavailable:
            progress.save("SOURCE_REVIEW", source_review="original-form-requires-server-or-session")
            raise
        if "response" in progress.state:
            workspace.apply(progress.state["response"])
            restore_cached_media(progress, workspace)
        if "response" not in progress.state or progress.state.get("feedback"):
            repository.prepare()
            request_generation(progress, workspace, progress.state.get("feedback"))
        prepared = False
        while True:
            try:
                media_checks = media_assets(progress, workspace)
                media_checks.update(check_media_references(workspace))
                repository.receive(workspace)
                if not prepared:
                    repository.prepare()
                    prepared = True
                formatting = format_website(repository, workspace)
                progress.save("FORMATTED", response=saved_response(workspace, progress.state["base_names"]), formatting=formatting)
                content_checks = check_source_preservation(workspace, progress.state["source"])
                checks = repository.check_build()
            except SiteValidationError as error:
                if progress.state.get("repair_round", 0) >= 2:
                    progress.save("VALIDATION_FAILED", validation_error=error.feedback)
                    raise
                progress.save("REPAIR_PENDING", feedback=error.feedback, validation_error=error.feedback)
                request_generation(progress, workspace, error.feedback)
                continue
            checks["formatting"] = "PASSED"
            checks.update(content_checks)
            checks.update(media_checks)
            progress.save("VALIDATED", checks=checks)
            return
