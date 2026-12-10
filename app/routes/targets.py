from flask import Blueprint, abort, jsonify, request
from sqlalchemy import String, cast, func, or_, select

from app.access import require_role
from app.database import database
from app.freelancer_statistics import freelancer_statistics
from app.models import Customer, Invoice, LeadAssignment, Target, User
from app.pagination import requested_page
from app.serialization import target_joins, target_record

targets = Blueprint("targets", __name__, url_prefix="/api")


@targets.get("/targets")
@require_role("ADMIN")
def list_targets():
    query = target_joins(select(Target, LeadAssignment, Customer, Invoice)).outerjoin(User, User.id == LeadAssignment.freelancer_id)
    workflow = request.args.get("workflow")
    if workflow:
        if workflow not in {"UNASSIGNED", "ASSIGNED", "PROCESSED"}:
            abort(400, "Ungültiger Lead-Bereich")
        if workflow == "PROCESSED":
            query = query.where(Target.telephone_status.not_in({"NOT_CALLED", "DEFERRED"}))
        else:
            assignment = LeadAssignment.id.is_(None) if workflow == "UNASSIGNED" else LeadAssignment.id.is_not(None)
            query = query.where(assignment, Target.telephone_status.in_({"NOT_CALLED", "DEFERRED"}))
    identifier = request.args.get("target_id")
    if identifier is not None:
        try:
            identifier = int(identifier)
        except ValueError:
            abort(400, "Ungültige Lead-ID")
        if identifier < 1:
            abort(400, "Ungültige Lead-ID")
        query = query.where(Target.id == identifier)
    search = request.args.get("search", "")
    if search:
        search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(
            or_(
                *(
                    cast(column, String).ilike(f"%{search}%", escape="\\")
                    for column in [
                        Target.id,
                        Target.url,
                        Target.contact_person,
                        Target.email,
                        Target.phone_number,
                        LeadAssignment.freelancer_id,
                        User.username,
                        Target.telephone_status,
                        Invoice.status,
                    ]
                )
            )
        )
    for parameter, column in [
        ("freelancer_id", LeadAssignment.freelancer_id),
        ("telephone_status", Target.telephone_status),
        ("invoice_status", Invoice.status),
    ]:
        value = request.args.get(parameter)
        if value:
            query = query.where(cast(column, String) == value)
    for parameter, column in [("email_approved", Target.email_approved), ("paid", Invoice.status == "PAID"), ("live", Customer.live)]:
        value = request.args.get(parameter)
        if value is not None:
            if value not in {"true", "false"}:
                abort(400, "Boolean-Filter muss true oder false sein")
            query = query.where(func.coalesce(column, False) == (value == "true"))
    sorting = {
        "id": Target.id,
        "url": Target.url,
        "contact_person": Target.contact_person,
        "email": Target.email,
        "phone_number": Target.phone_number,
        "freelancer_id": LeadAssignment.freelancer_id,
        "freelancer_username": User.username,
        "telephone_status": Target.telephone_status,
        "email_approved": Target.email_approved,
        "invoice_status": Invoice.status,
        "paid": func.coalesce(Invoice.status == "PAID", False),
        "live": func.coalesce(Customer.live, False),
    }
    column = sorting.get(request.args.get("sort", "id"))
    if column is None:
        abort(400, "Ungültige Sortierung")
    page, page_size = requested_page()
    count = database.session.scalar(select(func.count()).select_from(query.subquery()))
    direction = request.args.get("direction", "asc")
    if direction not in {"asc", "desc"}:
        abort(400, "Ungültige Sortierrichtung")
    query = query.order_by(column.desc() if direction == "desc" else column.asc(), Target.id).limit(page_size).offset((page - 1) * page_size)
    return jsonify(items=[target_record(*row) for row in database.session.execute(query)], total=count)


@targets.get("/freelancers/progress")
@require_role("ADMIN", "FREELANCER")
def freelancer_progress():
    return jsonify(freelancer_statistics())
