from sqlalchemy import select

from app.database import database
from app.mock_browser import run_browser_step
from app.mock_run_checks import publication_version, waiting
from app.mock_run_state import owned_run_site, save_mock_step
from app.models import MailDelivery, PortalAcceptance, PortalRequest, UpdateRequest
from app.preview_approval import approve_preview
from app.preview_approval_state import latest_build, review_context
from app.preview_requirements import manual_checks


def inspect_case_preview(case, updated=False):
    case, run, _, customer = owned_run_site(case.id)
    build = latest_build(customer)
    if updated:
        identifier = case.report["update_request_id"]
        if not build or build.update_request_id != identifier:
            waiting(False, "UPDATE", {"update_request_id": identifier})
    if build and build.status in {"SOURCE_REVIEW", "VALIDATION_FAILED", "WAITING_REPLY", "FAILED"}:
        raise ValueError("Mock-Erstellung konnte nicht automatisch abgeschlossen werden")
    kind = "UPDATE" if updated else "BUILD"
    payload = {"update_request_id": case.report["update_request_id"]} if updated else {"build_id": build.id} if build else {}
    waiting(build is not None and build.status == "PUSHED", kind, payload)
    state, _, _, publication, _ = review_context(case.slug)
    waiting(state["reason"] is None, "PREVIEW", {"build_id": build.id})
    key = "updated" if updated else "initial"
    proof = run_browser_step(case.id, "updated-preview" if updated else "preview", publication_version(build.id, publication))
    approve_preview(
        case.slug,
        {
            "build_id": build.id,
            "commit": publication["commit"],
            "sequence": publication["sequence"],
            "confirmed": True,
            "checks": dict.fromkeys(manual_checks, True),
        },
        run.requested_by,
    )
    save_mock_step(
        case,
        "UPDATED_ACCEPT" if updated else "INITIAL_MAIL",
        **{key: {"build_id": build.id, "publication": publication, "browser_task_id": proof["id"]}},
    )


def wait_initial_mail(case):
    delivery = database.session.scalar(select(MailDelivery).where(MailDelivery.business_key == "preview:" + case.customer_id))
    waiting(delivery is not None and delivery.status == "SENT", "MAIL", {"template": "PREVIEW", "customer_id": case.customer_id})
    save_mock_step(
        case,
        "INITIAL_ACCEPT",
        initial_mail={"delivery_id": delivery.id, "provider_id": delivery.provider_message_id, "content_sha256": delivery.content_sha256},
    )


def accept_case_version(case, updated=False):
    selected = case.report["updated" if updated else "initial"]
    run_browser_step(case.id, "accept", publication_version(selected["build_id"], selected["publication"]))
    acceptance = database.session.scalar(
        select(PortalAcceptance).where(PortalAcceptance.customer_id == case.customer_id, PortalAcceptance.build_id == selected["build_id"])
    )
    if not acceptance or acceptance.publication != selected["publication"]:
        raise ValueError("Kundenannahme gehört nicht zur geprüften Mock-Version")
    save_mock_step(case, "UPDATED_LIVE" if updated else "ORDER")


def request_case_update(case):
    selected = case.report["initial"]
    run_browser_step(case.id, "update", publication_version(selected["build_id"], selected["publication"]))
    marker = f"Mock-Update {case.slug[-2:]} {case.run_id[:6]}"
    requests = database.session.scalars(
        select(UpdateRequest).join(PortalRequest).where(UpdateRequest.customer_id == case.customer_id, UpdateRequest.content.contains(marker))
    ).all()
    if len(requests) != 1:
        raise ValueError("Portaländerung des Mock-Testlaufs ist nicht eindeutig")
    save_mock_step(case, "UPDATED_BUILD", update_request_id=requests[0].id)
