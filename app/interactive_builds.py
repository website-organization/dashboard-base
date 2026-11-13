from sqlalchemy import select

from app.database import database
from app.mock_run_checks import waiting
from app.models import AuditLog, PortalRequest, UpdateRequest, WebsiteBuild
from app.preview_approval_state import latest_build


def completed_admin_changes(case):
    requests = select(PortalRequest.id).where(PortalRequest.customer_id == case.customer_id)
    identifiers = {str(value) for value in database.session.scalars(requests)}
    events = database.session.scalars(select(AuditLog.entity).where(AuditLog.action == "REQUEST_ADMIN_DEMO_CHANGE", AuditLog.entity.in_(identifiers)))
    changed = select(PortalRequest.update_request_id).where(PortalRequest.id.in_([int(value) for value in events]))
    builds = list(
        database.session.scalars(
            select(WebsiteBuild).where(WebsiteBuild.customer_id == case.customer_id, WebsiteBuild.update_request_id.in_(changed))
        )
    )
    if any(build.status == "UNCHANGED" for build in builds):
        raise ValueError("Eine Adminänderung hat keine tatsächliche Website-Änderung erzeugt")
    return [build.id for build in builds if build.status == "PUSHED"]


def interactive_build(case, customer, updated):
    build = latest_build(customer)
    if not updated:
        return build
    identifier = case.report["update_request_id"]
    update = database.session.get(UpdateRequest, identifier)
    portal = database.session.scalar(
        select(PortalRequest.id).where(PortalRequest.customer_id == customer.id, PortalRequest.update_request_id == identifier)
    )
    if update is None or update.customer_id != customer.id or portal is None:
        raise ValueError("Die erwartete Promptänderung gehört nicht zum eigenen interaktiven Testkunden")
    own = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id, WebsiteBuild.update_request_id == identifier))
    if update.status in {"UNCHANGED", "WAITING_REPLY", "FAILED"} or own and own.status == "UNCHANGED":
        raise ValueError("Die angeforderte Promptänderung hat keine erfolgreiche tatsächliche Website-Änderung erzeugt")
    if build and build.update_request_id == identifier:
        return build
    if (
        own
        and own.status == "PUSHED"
        and build
        and build.update_request_id is not None
        and build.update_request_id > identifier
        and build.id in completed_admin_changes(case)
    ):
        return build
    waiting(False, "UPDATE", {"update_request_id": identifier})
