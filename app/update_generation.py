from datetime import UTC, datetime

from app.acceptance_release_plan import prepare_release_plan
from app.acceptance_static import check_built_sources
from app.agent_files import AgentFileError
from app.agent_generation import requested_changes
from app.agent_media import source_media_plan
from app.build_website_artifacts import pipeline_workspace, receive_website_artifact
from app.database import database
from app.mail_media_process import message_media
from app.media_cache import media_assets
from app.models import Customer, UpdateRequest
from app.pipeline_repository_baseline import remember_repository_baseline, repository_baseline_matches
from app.pipeline_round_actions import finish_pipeline_phase, run_round_action
from app.pipeline_workspace_resume import restore_pipeline_workspace
from app.portal_media import portal_media
from app.repository_publish import WebsiteRepositoryConflict
from app.technical_cleanup import ensure_technical_cleanup
from app.technical_cleanup_gate import technical_plan_matches
from app.update_context import authorized_update
from app.update_planning import prepare_update_plan
from app.update_rebase import restart_update
from app.update_resume_capture import prepare_update_capture
from app.website_generation import apply_repair_response, saved_response
from app.website_pipeline_phases import phase_position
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
    with pipeline_workspace(progress, progress.brief["slug"], repository.site, directory=directory) as workspace:
        original = workspace.fingerprint()
        if not repository_baseline_matches(progress, repository, workspace):
            restart_update(progress, repository)
        remember_repository_baseline(progress, repository)
        begin_pipeline_round(progress)
        phase = progress.state["pipeline"]["phase"]
        position = phase_position(progress.state["pipeline"])
        attachments = []
        if phase == 0:
            attachments = prepare_update_capture(progress, workspace, repository, original, update_attachments)
        restore_pipeline_workspace(progress, workspace, repository)
        if position <= phase_position(progress.state["pipeline"], 1):
            pipeline_phase(progress, 1)
            run_round_action(progress, 1, "update_plan", lambda: prepare_update_plan(progress, workspace))
            finish_pipeline_phase(progress, 1)
        if position <= phase_position(progress.state["pipeline"], 2):
            pipeline_phase(progress, 2)
            if phase > 0:
                attachments = run_round_action(progress, 2, "update_attachments", lambda: update_attachments(progress, workspace)) or []
            if "response" not in progress.state or progress.state.get("feedback"):
                run_round_action(progress, 2, "repository_setup", repository.prepare)
                run_round_action(
                    progress,
                    2,
                    "update_generation",
                    lambda: generate_update_changes(progress, workspace, attachments, progress.state.get("feedback")),
                )
            run_round_action(progress, 2, "media_materialization", lambda: media_assets(progress, workspace))
            run_round_action(progress, 2, "repository_receive", lambda: receive_website_artifact(progress, repository, workspace))
            run_round_action(
                progress, 2, "snapshot", lambda: progress.save("IMPLEMENTED", response=saved_response(workspace, progress.state["base_names"]))
            )
            finish_pipeline_phase(progress, 2)
        cleaned = ensure_technical_cleanup(progress, repository, workspace)
        if cleaned or position <= phase_position(progress.state["pipeline"], 3) or not technical_plan_matches(progress, workspace):
            prepare_release_plan(progress, repository, workspace)
        checks = check_built_sources(progress, workspace, repository)
        progress.save("PREPARED", checks=checks)
        return True
