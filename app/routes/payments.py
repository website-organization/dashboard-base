from datetime import UTC

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import aliased

from app.access import require_role
from app.database import database
from app.models import Invoice, Payment, PaymentReview, User
from app.payment_inventory import payment_inventory_query
from app.payment_lock import PaymentBusy, PaymentDataError
from app.payment_records import payment_record
from app.payment_review import review_payment
from app.requests import json_body

payments = Blueprint("payments", __name__, url_prefix="/api")


@payments.get("/payments")
@require_role("ADMIN")
def list_payments():
    status = request.args.get("status")
    review = request.args.get("needs_review")
    if status and status not in {"UNMATCHED", "MATCHED", "REFUND", "IGNORED"} or review not in {None, "true", "false"}:
        abort(400, "Ungültiger Zahlungsfilter")
    try:
        page, size = int(request.args.get("page", 1)), int(request.args.get("page_size", 25))
    except ValueError:
        abort(400, "Ungültige Zahlungsseite")
    if page < 1 or not 1 <= size <= 100:
        abort(400, "Ungültige Zahlungsseitengröße")
    query = payment_inventory_query()
    if status:
        query = query.where(Payment.status == status)
    if review is not None:
        condition = or_(
            Payment.status == "UNMATCHED",
            (Payment.status == "REFUND") & Payment.reverses_id.is_(None),
            func.coalesce(Invoice.received_amount > Invoice.amount, False),
        )
        query = query.where(condition if review == "true" else ~condition)
    total = database.session.scalar(select(func.count()).select_from(query.subquery()))
    records = database.session.scalars(query.order_by(Payment.id.desc()).offset((page - 1) * size).limit(size))
    return jsonify(items=[payment_record(payment) for payment in records], total=total)


@payments.post("/payments/<int:payment_id>/assignment")
@require_role("ADMIN")
def assign_payment(payment_id):
    if payment_id > 2147483647:
        abort(404, "Bankbuchung nicht vorhanden")
    value = json_body({"invoice_reference", "version", "confirmed", "reason"})
    if set(value) != {"invoice_reference", "version", "confirmed", "reason"}:
        abort(400, "Vollständige Zuordnung erforderlich")
    try:
        return jsonify(payment_record(review_payment(payment_id, value, g.user.id)))
    except PaymentBusy:
        abort(409, "Zahlungsabgleich läuft; bitte erneut laden")
    except PaymentDataError:
        abort(409, "Gespeicherte Zahlungsdaten müssen geprüft werden")


@payments.get("/payments/<int:payment_id>/reviews")
@require_role("ADMIN")
def payment_reviews(payment_id):
    if payment_id > 2147483647 or database.session.get(Payment, payment_id) is None:
        abort(404, "Bankbuchung nicht vorhanden")
    previous, current = aliased(Invoice), aliased(Invoice)
    query = (
        select(PaymentReview, User.username, previous.reference, current.reference)
        .join(User, User.id == PaymentReview.actor_id)
        .outerjoin(previous, previous.id == PaymentReview.previous_invoice_id)
        .outerjoin(current, current.id == PaymentReview.invoice_id)
        .where(PaymentReview.payment_id == payment_id)
        .order_by(PaymentReview.id.desc())
        .limit(50)
    )
    return jsonify(
        [
            {
                "id": review.id,
                "actor": actor,
                "previous_invoice": before,
                "invoice": after,
                "reason": review.reason,
                "created_at": review.created_at.astimezone(UTC).isoformat(),
            }
            for review, actor, before, after in database.session.execute(query)
        ]
    )
