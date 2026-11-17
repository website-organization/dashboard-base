from sqlalchemy import select

from app.database import database
from app.interactive_browser import finish_requested_browser
from app.interactive_state import interactive_permission, interactive_transition, record_interactive_event
from app.mock_browser import run_browser_step
from app.mock_browser_failures import BrowserStepFailure
from app.mock_run_checks import publication_version
from app.mock_run_state import owned_run_site
from app.models import MockBrowserTask, PortalRequest, UpdateRequest, WebsiteBuild
from app.update_rollback import rollback_portal_update

recoverable_layout_errors = frozenset({"TEXT_CLIPPED", "LAYOUT_OVERFLOW"})


def pause_for_update_reply(case, build, recovery=None):
    portal = database.session.scalar(select(PortalRequest).where(PortalRequest.update_request_id == build.update_request_id))
    if portal is None or portal.customer_id != case.customer_id or not portal.question:
        raise ValueError("Die eigene offene Kundenrückfrage fehlt")
    selected = case.report["updated" if case.report.get("completed_update_builds") else "initial"]
    publication = recovery["publication"] if recovery else selected["publication"]
    return_stage = "INITIAL_BUILD" if case.stage in {"INITIAL_BUILD", "ADMIN_REVIEW"} else "UPDATED_BUILD"
    if case.stage == "UPDATE_REPLY":
        return_stage = case.report["reply"].get("return_stage", "UPDATED_BUILD")
    reply = {"request_id": portal.id, "build_id": build.id, "publication": publication, "return_stage": return_stage}
    histories = list(case.report.get("recovered_updates", []))
    if recovery and not any(item["build_id"] == build.id for item in histories):
        histories.append({"build_id": build.id, "update_request_id": build.update_request_id, **recovery})
        _, run, _, _ = owned_run_site(case.id)
        record_interactive_event(run, "UPDATE_ROLLED_BACK", build_id=build.id, reason=recovery["failure"]["error"])
    interactive_transition(case, "UPDATE_REPLY", reply=reply, recovered_updates=histories)
    interactive_permission(case)


def observe_update_question(case, identifier=None):
    identifier = case.report["update_request_id"] if identifier is None else identifier
    build = database.session.scalar(
        select(WebsiteBuild).where(WebsiteBuild.customer_id == case.customer_id, WebsiteBuild.update_request_id == identifier)
    )
    if build is None:
        return False
    recovery = (build.review or {}).get("recovery")
    update = database.session.get(UpdateRequest, identifier)
    if recovery and (recovery["state"] != "RESTORED" or update.status not in {"WAITING_REPLY", "ANSWERED"}):
        recovery = rollback_portal_update(build.id, recovery["failure"])
    update = database.session.get(UpdateRequest, identifier)
    if update.status not in {"WAITING_REPLY", "ANSWERED"}:
        return False
    pause_for_update_reply(case, build, recovery)
    return True


def recover_interactive_update(case, build, version, error):
    if not isinstance(error, BrowserStepFailure) or error.code not in recoverable_layout_errors or not build.update_request_id:
        raise error
    task = database.session.scalar(
        select(MockBrowserTask).where(MockBrowserTask.case_id == case.id, MockBrowserTask.operation == "review", MockBrowserTask.version == version)
    )
    proof = task.proof if task else None
    if not task or task.status != "FAILED" or not proof or proof.get("id") != task.id or proof.get("error") != error.code:
        raise error
    failure = {"task_id": task.id, "version": version, "error": error.code}
    recovery = rollback_portal_update(build.id, failure)
    pause_for_update_reply(case, build, recovery)


def answer_interactive_question(case):
    case, _, _, _ = owned_run_site(case.id)
    selected = case.report["reply"]
    query = select(PortalRequest).where(PortalRequest.customer_id == case.customer_id, PortalRequest.reply_to_id == selected["request_id"])
    replies = list(database.session.scalars(query))
    if not replies and interactive_permission(case):
        run_browser_step(case.id, "reply", publication_version(selected["build_id"], selected["publication"]))
        replies = list(database.session.scalars(query))
    if len(replies) > 1:
        raise ValueError("Die eigene Kundenrückfrage besitzt mehrere Antworten")
    if replies:
        finish_requested_browser(case, "reply", selected)
        return_stage = selected.get("return_stage", "UPDATED_BUILD")
        if return_stage == "INITIAL_BUILD" and observe_update_question(case, replies[0].update_request_id):
            return
        interactive_transition(case, return_stage, update_request_id=replies[0].update_request_id)
