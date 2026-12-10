from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from flask import abort, g, request
from sqlalchemy import select

from app.database import database
from app.models import Customer, Invoice, LeadAssignment, Target, User
from app.serialization import target_joins


def statistics_period():
    start, end = request.args.get("from"), request.args.get("to")
    if start is None and end is None:
        return None
    try:
        first, last = date.fromisoformat(start or ""), date.fromisoformat(end or "")
    except ValueError:
        abort(400, "Gültiges Anfangs- und Enddatum erforderlich")
    if first > last or last == date.max or first.isoformat() != start or last.isoformat() != end:
        abort(400, "Ungültiger Statistikzeitraum")
    timezone = ZoneInfo("Europe/Berlin")
    return datetime.combine(first, time.min, timezone), datetime.combine(last + timedelta(days=1), time.min, timezone)


def freelancer_statistics():
    period = statistics_period()
    query = select(User).where(User.role == "FREELANCER")
    identifier = request.args.get("freelancer_id", type=int)
    if "freelancer_id" in request.args and (identifier is None or identifier < 1):
        abort(400, "Ungültige Freelancer-ID")
    if identifier is not None and identifier > 2147483647:
        abort(404, "Freelancer nicht gefunden")
    if g.user.role == "FREELANCER":
        if identifier is not None and identifier != g.user.id:
            abort(403, "Nur eigene Statistiken zugänglich")
        query = query.where(User.id == g.user.id)
    elif identifier is not None:
        query = query.where(User.id == identifier)
    records = []
    for user in database.session.scalars(query.order_by(User.id)):
        leads = target_joins(select(Target, LeadAssignment, Customer, Invoice)).where(LeadAssignment.freelancer_id == user.id)
        if period:
            leads = leads.where(LeadAssignment.assigned_at >= period[0], LeadAssignment.assigned_at < period[1])
        rows = database.session.execute(leads).all()
        paid = sum(bool(invoice and invoice.status == "PAID") for *_, invoice in rows)
        records.append(
            {
                "id": user.id,
                "username": user.username,
                "assigned": len(rows),
                "processed": sum(target.telephone_status not in {"NOT_CALLED", "DEFERRED"} for target, *_ in rows),
                "contacted": sum(target.telephone_status in {"EMAIL_APPROVED", "REJECTED", "NOT_SUITABLE"} for target, *_ in rows),
                "approved": sum(target.email_approved for target, *_ in rows),
                "paid": paid,
                "commission_eur": paid * 50,
            }
        )
    if identifier is not None and not records:
        abort(404, "Freelancer nicht gefunden")
    return records
