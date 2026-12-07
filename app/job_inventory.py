from datetime import UTC, datetime

from flask import abort, request
from sqlalchemy import String, cast, func, or_, select

from app.customer_access import customer_access_allowed
from app.database import database
from app.job_cleanup_request import can_cleanup, cleanup_pending
from app.job_context import system_kinds
from app.job_deletion_request import can_delete_job, deletion_pending
from app.job_descriptions import failure_description, job_step, kind_labels, status_labels
from app.job_display_status import displayed_status, displayed_status_expression
from app.job_report_files import report_file_sizes
from app.job_report_storage import report_sizes
from app.job_retry_reason import retry_blocked_reason
from app.job_workflow_query import workflow_query, workflow_root
from app.models import Customer, Domain, Job, Target
from app.pagination import requested_page
from app.portal_address import admin_review_url

views = {"RUNNING": ["RUNNING"], "WAITING": ["PENDING"], "FAILED": ["FAILED"], "HISTORY": ["DONE", "COMPLETED", "FAILED", "CANCELLED"]}


def job_record(row, review=None, report_bytes=0, report_file_bytes=0):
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
        "reason": "Die vollständige Löschung ist fehlgeschlagen. Details stehen im technischen Verlauf; Erneut löschen ist möglich."
        if job.wait_reason == "DELETE_FAILED"
        else failure_description(job.last_error),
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
        "report_file_bytes": report_file_bytes,
        "reports_deleted": job.report_deleted_at is not None,
        "paused": job.paused,
        "data_cleaned": job.data_cleaned,
        "cleanup_pending": cleanup_pending(job),
        "can_cleanup": can_cleanup(job),
        "can_delete": can_delete_job(job, build),
        "deletion_pending": deletion_pending(job),
        "can_retry": blocked is None,
        "retry_blocked_reason": blocked,
        "at": at.isoformat() if at else None,
        "available_at": job.available_at.isoformat(),
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


def workflow_record(row, review=None, report_bytes=None, report_file_bytes=None):
    root = row[5]
    if report_bytes is None:
        report_bytes = report_sizes([row[4].id]).get(row[4].id, 0) if row[4] else 0
    if report_file_bytes is None:
        report_file_bytes = report_file_sizes([row[4].id]).get(row[4].id, 0) if row[4] else 0
    result = job_record(row[:5], review, report_bytes, report_file_bytes)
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
    if view not in views or len(search) > 200 or system not in {"true", "false"} or result not in {"ALL", "DONE", "COMPLETED", "FAILED", "CANCELLED"}:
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
    files = report_file_sizes(row[4].id for row in rows if row[4])
    return {
        "items": [
            workflow_record(row, report_bytes=sizes.get(row[4].id, 0) if row[4] else 0, report_file_bytes=files.get(row[4].id, 0) if row[4] else 0)
            for row in rows
        ],
        "total": total,
        "counts": counts,
        "observed_at": datetime.now(UTC).isoformat(),
    }
