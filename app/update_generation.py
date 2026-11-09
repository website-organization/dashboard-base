from datetime import UTC, datetime

from flask import current_app

from app.agent_cli import generate_changes
from app.agent_files import AgentFileError
from app.agent_media import source_media_plan
from app.agent_workspace import agent_workspace
from app.database import database
from app.mail_media_process import message_media
from app.media_cache import media_assets, restore_cached_media
from app.media_references import check_media_references
from app.models import Customer, UpdateRequest
from app.portal_media import portal_media
from app.repository_publish import WebsiteRepositoryConflict
from app.update_context import authorized_update
from app.update_rebase import restart_update
from app.update_validation import check_updated_website, update_source
from app.website_format import format_website
from app.website_generation import saved_response
from app.website_validation import SiteValidationError


def update_attachments(progress, workspace):
    request = database.session.get(UpdateRequest, progress.brief["update_request_id"])
    record = authorized_update(request)
    entries = portal_media(record) if request.message_id.startswith("portal:") else message_media(record.content)
    if entries:
        plan = [{"path": entry["path"], "url": "https://attachments.invalid/" + entry["sha256"]} for entry in entries]
        source = {"pages": [{"media": plan}]}
        source_media_plan(plan, source, {"files": [], "delete": []})
    previous = workspace.files()
    if any(entry["path"] in previous and previous[entry["path"]] != entry["content"] for entry in entries):
        raise AgentFileError("Nachrichtenmedium widerspricht einer vorhandenen Website-Datei")
    workspace.receive_media({entry["path"]: entry["content"] for entry in entries})
    customer = database.session.get(Customer, request.customer_id)
    return [
        {
            key: value.replace(customer.id, "[Kunden-ID]").replace(customer.access_code, "[Kunden-ID]") if key == "name" else value
            for key, value in entry.items()
            if key != "content"
        }
        for entry in entries
    ]


def generate_update_changes(progress, workspace, attachments, feedback=None):
    progress.verify()
    brief = {**progress.brief, "current_website": progress.state["source"], "mail_attachments": attachments}
    if feedback:
        brief["validation_feedback"] = feedback
    response = generate_changes(
        workspace,
        brief,
        binary=current_app.config["CODEX_BINARY"],
        authentication_directory=current_app.config.get("CODEX_HOME"),
        timeout=current_app.config["CODEX_TIMEOUT"],
    )
    plan = source_media_plan(response.pop("media", []), progress.state["source"], response)
    workspace.apply(response)
    progress.save(
        "GENERATED",
        response=saved_response(workspace, progress.state["base_names"]),
        media_plan=plan,
        no_changes=not response["files"] and not response["delete"] and not plan,
        repair_round=progress.state.get("repair_round", 0) + bool(feedback),
        feedback=None,
        validation_error=None,
        generated_at=datetime.now(UTC).isoformat(),
    )


def generate_update(progress, repository, directory):
    if not repository.site.is_dir():
        raise WebsiteRepositoryConflict("Für die Änderung fehlt die bestehende Website")
    with agent_workspace(progress.brief["slug"], repository.site, directory=directory) as workspace:
        original = workspace.fingerprint()
        if progress.state.get("base_fingerprint") not in {None, original}:
            restart_update(progress, repository)
        source = update_source(workspace, progress.brief["requested_changes"])
        attachments = update_attachments(progress, workspace)
        if "source" not in progress.state:
            progress.save(
                "SOURCE_READY",
                source=source,
                base_fingerprint=original,
                base_sha=repository.git("rev-parse", "HEAD"),
                base_names=list(workspace.files()),
            )
        if "response" in progress.state:
            workspace.apply(progress.state["response"])
            restore_cached_media(progress, workspace)
        if "response" not in progress.state or progress.state.get("feedback"):
            repository.prepare()
            generate_update_changes(progress, workspace, attachments, progress.state.get("feedback"))
        prepared = False
        while True:
            try:
                if progress.state.get("no_changes"):
                    return False
                media_checks = media_assets(progress, workspace)
                if workspace.fingerprint() == original:
                    return False
                media_checks.update(check_media_references(workspace))
                repository.receive(workspace)
                if not prepared:
                    repository.prepare()
                    prepared = True
                formatting = format_website(repository, workspace)
                progress.save("FORMATTED", response=saved_response(workspace, progress.state["base_names"]), formatting=formatting)
                content_checks = check_updated_website(workspace, progress.state["source"])
                checks = repository.check_build()
            except SiteValidationError as error:
                if progress.state.get("repair_round", 0) >= 2:
                    progress.save("VALIDATION_FAILED", validation_error=error.feedback)
                    raise
                progress.save("REPAIR_PENDING", feedback=error.feedback, validation_error=error.feedback)
                generate_update_changes(progress, workspace, attachments, error.feedback)
                continue
            progress.save("VALIDATED", checks={**checks, **content_checks, **media_checks, "formatting": "PASSED"})
            return True
