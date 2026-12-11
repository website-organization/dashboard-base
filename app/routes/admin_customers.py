from io import BytesIO

from flask import Blueprint, abort, g, jsonify, request, send_file
from sqlalchemy import select

from app.access import require_role
from app.build_progress import BuildAlreadyRunning
from app.customer_deletion import delete_unstarted_customer
from app.customer_documents import delivery_pdfs
from app.customer_inventory import customer_query, customer_record, list_customer_inventory
from app.database import database
from app.demo_preparation import start_review_build
from app.job_deferred import JobDeferred
from app.models import Customer, MailDelivery
from app.payment_lock import PaymentBusy, payment_lock
from app.preview_approval import approve_preview
from app.preview_approval_state import latest_build
from app.requests import json_body
from app.website_health import HealthAlreadyRunning
from app.website_publication import PublicationUnavailable

admin_customers = Blueprint("admin_customers", __name__, url_prefix="/api/admin/customers")


@admin_customers.delete("/<customer_id>")
@require_role("ADMIN")
def delete_customer(customer_id):
    try:
        delete_unstarted_customer(customer_id, g.user.id)
    except (BuildAlreadyRunning, JobDeferred) as error:
        abort(409, str(error))
    return "", 204


@admin_customers.get("")
@require_role("ADMIN")
def list_customers():
    return jsonify(list_customer_inventory())


@admin_customers.get("/<customer_id>")
@require_role("ADMIN")
def get_customer(customer_id):
    query, _ = customer_query()
    row = database.session.execute(query.where(Customer.access_code == customer_id)).first()
    if row is None:
        abort(404, "Kunde nicht gefunden")
    return jsonify(customer_record(row))


@admin_customers.post("/<customer_id>/approval")
@require_role("ADMIN")
def approve_customer(customer_id):
    customer = database.session.scalar(select(Customer).where(Customer.access_code == customer_id))
    if not customer:
        abort(404, "Kunde nicht gefunden")
    try:
        with payment_lock():
            return jsonify(approve_preview(customer.slug, request.get_json(), g.user.id, paid_customer_id=customer_id))
    except PublicationUnavailable as error:
        abort(503, str(error))
    except (PaymentBusy, BuildAlreadyRunning, HealthAlreadyRunning) as error:
        abort(409, str(error))


@admin_customers.get("/<customer_id>/documents/<int:delivery_id>/<int:part_id>")
@require_role("ADMIN")
def download_sent_document(customer_id, delivery_id, part_id):
    delivery = database.session.scalar(
        select(MailDelivery)
        .join(Customer, Customer.id == MailDelivery.customer_id)
        .where(Customer.access_code == customer_id, MailDelivery.id == delivery_id, MailDelivery.template.in_(["PREVIEW", "INVOICE"]))
    )
    if delivery:
        for index, _, content in delivery_pdfs(delivery):
            if index == part_id:
                return send_file(BytesIO(content), mimetype="application/pdf", download_name=f"Versand-{delivery_id}-{index}.pdf", etag=False)
    abort(404, "Unverändertes versandtes PDF nicht vorhanden")


@admin_customers.post("/<customer_id>/demo")
@require_role("ADMIN")
def create_customer_demo(customer_id):
    json_body(set())
    query, category = customer_query()
    row = database.session.execute(query.where(Customer.access_code == customer_id, category == "DEMO_NOT_STARTED")).first()
    if row is None:
        abort(409, "Dieser Kunde besitzt keine abgebrochene Demoerstellung. Bitte den aktuellen Stand laden.")
    build = latest_build(row[0])
    start_review_build(row[0], g.user.id, build.id if build else 0)
    return jsonify(status="ok"), 202
