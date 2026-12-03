from datetime import UTC, datetime

from flask import abort, request
from sqlalchemy import String, cast, func, or_, select

from app.customer_access import customer_access_allowed
from app.database import database
from app.job_context import system_kinds
from app.job_cleanup_request import can_cleanup, cleanup_pending
from app.job_descriptions import failure_description, job_step, kind_labels, status_labels
from app.job_display_status import displayed_status, displayed_status_expression
from app.job_report_storage import report_sizes
from app.job_retry import build_retry_blocker
from app.job_workflow_query import workflow_query, workflow_root
from app.models import Customer, Domain, Job, Target, UpdateRequest, WebsiteBuild
from app.pagination import requested_page
from app.portal_address import admin_review_url

views = {"RUNNING": ["RUNNING"], "WAITING": ["PENDING"], "FAILED": ["FAILED"], "HISTORY": ["DONE", "FAILED", "CANCELLED"]}


def retry_blocked_reason(job):
    if job.status != "FAILED":
        return "Nur fehlgeschlagene Aufträge können erneut gestartet werden."
    if cleanup_pending(job):
        return "Die Arbeitsdaten werden noch bereinigt."
    if job.data_cleaned is True and job.kind in {"BUILD", "PREVIEW", "UPDATE"}:
        return "Die Arbeitsdaten wurden bereinigt. Bitte die Demo oder Änderung neu erstellen."
    if job.kind in {"MOCK_RUN", "ADMIN_TEST", "E2E_SEQUENCE"}:
        return "Tests bitte im Test-Tab mit einem neuen Lauf starten."
    if job.kind not in kind_labels:
        return "Für diese Auftragsart ist kein sicherer Neustart vorgesehen."
    if not isinstance(job.payload, dict):
        return "Der gespeicherte Auftragskontext ist ungültig."
    if job.kind in {"BUILD", "PREVIEW", "UPDATE"}:
        key = "update_request_id" if job.kind == "UPDATE" else "build_id"
        identifier = job.payload.get(key)
        if set(job.payload) != {key} or type(identifier) is not int or not 1 <= identifier <= 2147483647:
            return "Der Website-Auftrag besitzt keinen gültigen Kontext."
        record = database.session.get(UpdateRequest if job.kind == "UPDATE" else WebsiteBuild, identifier)
        if record is None:
            return "Der zugehörige Website- oder Änderungsauftrag ist nicht mehr vorhanden."
        customer = database.session.get(Customer, record.customer_id)
        target = database.session.get(Target, customer.target_id) if customer else None
        if not target or not target.email_approved or not target.consent_at or target.telephone_status != "EMAIL_APPROVED":
            return "Für diesen Lead fehlt die aktuelle Freigabe zur Website-Bearbeitung."
        build = record if job.kind != "UPDATE" else database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == identifier))
        if job.kind == "PREVIEW" and build.status != "PUSHED":
            return "Bitte zuerst die Website-Erstellung erfolgreich abschließen."
        blocked = build_retry_blocker(build) if job.kind != "PREVIEW" else None
        if blocked:
            return blocked
    if job.last_error == "MailDeliveryUncertain":
        return failure_description(job.last_error)
    if job.kind == "PUBLISH":
        if type(job.payload.get("domain_id")) is not int or type(job.payload.get("generation")) is not int:
            return "Der gespeicherte Domain-Auftragskontext ist ungültig."
        domain = database.session.get(Domain, job.payload.get("domain_id"))
        if not domain or domain.publish_generation != job.payload.get("generation") or not domain.publish_request:
            return "Dieser Domain-Auftrag wurde ersetzt oder seine Zuordnung fehlt."
    return None


def job_record(row, review=None, report_bytes=0):
    job, customer, target, domain, build = row
    blocked = retry_blocked_reason(job)
    website_available = bool(customer and customer_access_allowed(customer))
    consent = bool(target and target.email_approved and target.consent_at and target.telephone_status == "EMAIL_APPROVED")
    status = displayed_status(job)
    at = job.started_at if status == "RUNNING" else job.queued_at if status == "PENDING" else job.finished_at
    return {
        "id": job.id,
        "kind": job.kind,
        "label": kind_labels.get(job.kind, job.kind),
        "status": status,
        "status_label": status_labels.get(status, status),
        "attempts": job.run_sequence,
        "last_error": job.last_error,
        "reason": failure_description(job.last_error),
        "step": job_step(job, build, review),
        "system": job.kind in system_kinds,
        "customer_id": customer.access_code if customer and consent else None,
        "target_id": target.id if target else None,
        "customer_name": target.contact_person if target else None,
        "slug": customer.slug if customer else None,
        "domain": domain.hostname if domain else None,
        "website_available": website_available,
        "review_url": admin_review_url(customer.access_code) if customer and consent else None,
        "report_bytes": report_bytes,
        "reports_deleted": job.report_deleted_at is not None,
        "paused": job.paused,
        "data_cleaned": job.data_cleaned,
        "cleanup_pending": cleanup_pending(job),
        "can_cleanup": can_cleanup(job),
        "can_retry": blocked is None,
        "retry_blocked_reason": blocked,
        "at": at.isoformat() if at else None,
        "available_at": job.available_at.isoformat(),
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


def workflow_record(row, review=None, report_bytes=None):
    root = row[5]
    if report_bytes is None:
        report_bytes = report_sizes([row[4].id]).get(row[4].id, 0) if row[4] else 0
    result = job_record(row[:5], review, report_bytes)
    result.update(
        id=root.id, kind=root.kind, label=kind_labels.get(root.kind, root.kind), created_at=root.created_at.isoformat() if root.created_at else None
    )
    started = row[6] or root.started_at
    result["started_at"] = started.isoformat() if started else result["started_at"]
    if result["status"] == "RUNNING":
        result["at"] = result["started_at"]
    return result


def list_job_inventory():
    page, size = requested_page()
    view, search = request.args.get("view", "RUNNING"), request.args.get("search", "").strip()
    system, result = request.args.get("include_system", "false"), request.args.get("result", "ALL")
    if view not in views or len(search) > 200 or system not in {"true", "false"} or result not in {"ALL", "DONE", "FAILED", "CANCELLED"}:
        abort(400, "Ungültiger Auftragsfilter")
    query = workflow_query()
    if search:
        fields = [cast(workflow_root.id, String), workflow_root.kind, Customer.access_code, Customer.slug, Target.contact_person, Domain.hostname]
        matching_kinds = [key for key, label in kind_labels.items() if search.casefold() in label.casefold()]
        query = query.where(or_(*(field.icontains(search, autoescape=True) for field in fields), workflow_root.kind.in_(matching_kinds)))
    if system == "false":
        query = query.where(or_(Job.kind.not_in(system_kinds), Job.status == "FAILED"))
    status = displayed_status_expression()
    records = query.add_columns(status.label("display_status")).subquery()
    status_counts = dict(database.session.execute(select(records.c.display_status, func.count()).group_by(records.c.display_status)).all())
    counts = {name: sum(status_counts.get(status, 0) for status in statuses) for name, statuses in views.items()}
    query = query.where(status.in_(views[view]))
    if view == "HISTORY" and result != "ALL":
        query = query.where(Job.status == result)
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    at = Job.started_at if view == "RUNNING" else Job.queued_at if view == "WAITING" else Job.finished_at
    rows = list(database.session.execute(query.order_by(at.desc().nullslast(), Job.id.desc()).offset((page - 1) * size).limit(size)))
    sizes = report_sizes(row[4].id for row in rows if row[4])
    return {
        "items": [workflow_record(row, report_bytes=sizes.get(row[4].id, 0) if row[4] else 0) for row in rows],
        "total": total,
        "counts": counts,
        "observed_at": datetime.now(UTC).isoformat(),
    }
