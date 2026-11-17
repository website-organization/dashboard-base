import hashlib

from flask import current_app
from sqlalchemy import select

from app.customer_inventory import list_customer_inventory
from app.database import database
from app.demo_preparation import active_demo_jobs
from app.mail_inventory import mail_record
from app.mock_run_checks import waiting
from app.models import Customer, MailDelivery, PortalAcceptance
from app.portal_acceptance_state import valid_acceptance
from app.website_inventory import website_inventory

stage_categories = {
    "INITIAL_BUILD": {"DEMO_PREPARING", "DEMO_UPDATING"},
    "ADMIN_REVIEW": {"DEMO_REVIEW"},
    "INITIAL_ACCEPT": {"MAIL_SENT", "INVOICE_REQUESTED"},
    "ORDER": {"MAIL_SENT", "INVOICE_REQUESTED"},
    "INVOICE": {"INVOICE_REQUESTED"},
    "PAYMENT": {"INVOICE_REQUESTED"},
    "DOMAIN": {"PAID_DNS_PENDING", "LIVE_PREPARING", "LIVE"},
    "LIVE": {"LIVE_PREPARING", "LIVE"},
    "UPDATE": {"LIVE"},
    "COMPLETE": {"LIVE"},
}


def interactive_customer_view(case, stage):
    allowed = stage_categories.get(stage)
    if allowed is None:
        return None
    if stage == "INITIAL_BUILD" and case.stage in {"ADMIN_REVIEW", "UPDATE_REPLY"}:
        allowed = allowed | {"DEMO_REVIEW"}
    customer = database.session.get(Customer, case.customer_id)
    if customer is None:
        raise ValueError("Eigener interaktiver Kunde für die Ansichtsprüfung fehlt")
    with current_app.test_request_context("/api/admin/customers", query_string={"search": case.slug, "page_size": 50}):
        items = list_customer_inventory()["items"]
    records = [item for item in items if item["customer_id"] == customer.access_code]
    if stage in {"INITIAL_BUILD", "ADMIN_REVIEW"} and active_demo_jobs(customer):
        waiting(bool(records and records[0]["category"] in allowed))
    if len(records) != 1 or records[0]["category"] not in allowed:
        raise ValueError("Eigener Testkunde erscheint nicht im fachlich zugehörigen Kunden-Tab")
    return {"category": records[0]["category"], "target_id": records[0]["target_id"], "slug": records[0]["slug"]}


def interactive_sent_mail(case):
    delivery = database.session.scalar(select(MailDelivery).where(MailDelivery.business_key == "preview:" + case.customer_id))
    if (
        delivery is None
        or delivery.status != "SENT"
        or delivery.context.get("interactive_test") != {"run_id": case.run_id, "external_delivery": "SIMULATED"}
        or hashlib.sha256(delivery.content).hexdigest() != delivery.content_sha256
    ):
        raise ValueError("Eigene simulierte Vorschau-Mail ist nicht unverändert unter Gesendet gespeichert")
    record = mail_record(delivery)
    return {"delivery_id": record["id"], "status": record["status"], "content_sha256": delivery.content_sha256, "external_delivery": "SIMULATED"}


def interactive_view_evidence(case, stage, report):
    customer = interactive_customer_view(case, stage)
    if customer is None:
        return None
    result = {"stage": stage, "customer": customer}
    if stage not in {"INITIAL_ACCEPT", "UPDATE", "COMPLETE"}:
        return result
    records = website_inventory(only_slug=case.slug)
    if len(records) != 1:
        raise ValueError("Eigene interaktive Website fehlt in der Website-Übersicht")
    website = records[0]
    if website["preview_hosting_ipv4"] != "31.70.152.194":
        raise ValueError("Interaktive Vorschau muss auf dem Dashboard-Server bleiben")
    if stage == "INITIAL_ACCEPT":
        selected = report["initial"]["publication"]
        if website["preview_commit"] != selected["commit"] or website["preview_sequence"] != selected["sequence"]:
            raise ValueError("Versendete eigene Demo-Version fehlt unter Demowebsites")
        if not website["preview_available"]:
            acceptance = database.session.scalar(
                select(PortalAcceptance).where(
                    PortalAcceptance.customer_id == case.customer_id, PortalAcceptance.build_id == report["initial"]["build_id"]
                )
            )
            if not valid_acceptance(acceptance) or acceptance.publication != selected:
                raise ValueError("Geschlossene interaktive Vorschau besitzt keine gültige Annahme der versendeten Version")
            result["accepted_before_observation"] = True
        result["mail"] = interactive_sent_mail(case)
    elif (
        not website["production_available"] or website["mode"] != "LIVE" or not website["hosting_ipv4"] or website["hosting_ipv4"] == "31.70.152.194"
    ):
        raise ValueError("Eigene interaktive Liveseite muss auf einem zugeteilten Kundenhostingserver aktiv sein")
    result["website"] = {
        key: website[key]
        for key in ["slug", "mode", "preview_available", "production_available", "preview_hosting_ipv4", "hosting_ipv4", "commit", "domain"]
    }
    return result
