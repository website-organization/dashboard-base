from datetime import UTC, datetime

from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_static import check_built_sources
from app.agent_files import AgentFileError
from app.agent_generation import requested_changes
from app.agent_media import source_media_plan
from app.agent_workspace import agent_workspace
from app.database import database
from app.mail_media_process import message_media
from app.media_cache import media_assets, restore_cached_media
from app.models import Customer, UpdateRequest
from app.pipeline_repository_baseline import remember_repository_baseline, repository_baseline_matches
from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.portal_media import portal_media
from app.repository_publish import WebsiteRepositoryConflict
from app.source_resource_preparation import prepare_source_resources
from app.update_baseline import inherit_update_baseline
from app.update_context import authorized_update
from app.update_planning import prepare_update_plan, update_reference_views
from app.update_rebase import restart_update
from app.update_validation import update_source
from app.website_generation import apply_repair_response, saved_response
from app.website_pipeline_preparation import begin_pipeline_round
from app.website_pipeline_state import pipeline_phase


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
    brief = {
        **progress.brief,
        "current_website": progress.state.get("update_source", progress.state["source"]),
        "mail_attachments": attachments,
        "update_plan": progress.state.get("update_plan"),
    }
    if feedback:
        brief["validation_feedback"] = feedback
    response = requested_changes(progress, workspace, brief, feedback)
    source = {**progress.state["source"], "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
    plan = apply_repair_response(progress, workspace, response, source=source)
    progress.save(
        "GENERATED",
        response=saved_response(workspace, progress.state["base_names"]),
        media_plan=plan,
        no_changes=not response["files"] and not response["delete"] and not plan,
        feedback=None,
        validation_error=None,
        generated_at=datetime.now(UTC).isoformat(),
    )


def generate_update(progress, repository, directory):
    if not repository.site.is_dir():
        raise WebsiteRepositoryConflict("Für die Änderung fehlt die bestehende Website")
    with agent_workspace(progress.brief["slug"], repository.site, directory=directory) as workspace:
        original = workspace.fingerprint()
        if not repository_baseline_matches(progress, repository, workspace):
            restart_update(progress, repository)
        remember_repository_baseline(progress, repository)
        begin_pipeline_round(progress)
        source = run_round_action(progress, 0, "update_source", lambda: update_source(workspace, progress.brief["requested_changes"]))
        attachments = run_round_action(progress, 0, "update_attachments", lambda: update_attachments(progress, workspace)) or []
        if source and not progress.state.get("source", {}).get("pages"):
            progress.save(
                "SOURCE_READY",
                source=source,
                base_fingerprint=original,
                base_sha=repository.git("rev-parse", "HEAD"),
                base_names=list(workspace.files()),
                source_function_policy=1,
                source_presentation_policy=1,
            )
        if source:
            run_round_action(progress, 0, "update_baseline", lambda: inherit_update_baseline(progress, repository, workspace, source))
        if progress.state.get("source", {}).get("pages"):
            run_round_action(progress, 0, "update_resources", lambda: prepare_source_resources(progress, workspace.root, update=True))
            run_round_action(progress, 0, "update_references", lambda: update_reference_views(progress, repository))
        if "response" in progress.state:
            run_round_action(progress, 0, "restore_response", lambda: workspace.apply(progress.state["response"]))
            run_round_action(progress, 0, "restore_media", lambda: restore_cached_media(progress, workspace))
        finish_pipeline_phase(progress, 0)
        pipeline_phase(progress, 1)
        run_round_action(progress, 1, "update_plan", lambda: prepare_update_plan(progress, workspace))
        finish_pipeline_phase(progress, 1)
        pipeline_phase(progress, 2)
        if "response" not in progress.state or progress.state.get("feedback"):
            run_round_action(progress, 2, "repository_setup", repository.prepare)
            run_round_action(
                progress,
                2,
                "update_generation",
                lambda: generate_update_changes(progress, workspace, attachments, progress.state.get("feedback")),
            )
        run_round_action(progress, 2, "media_materialization", lambda: media_assets(progress, workspace))
        run_round_action(progress, 2, "repository_receive", lambda: repository.receive(workspace))
        run_round_action(
            progress, 2, "snapshot", lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state["base_names"]))
        )
        finish_pipeline_phase(progress, 2)
        prepare_release_plan(progress, repository, workspace)
        checks = check_built_sources(progress, workspace, repository)
        progress.save("PREPARED", checks=checks)
        return True
