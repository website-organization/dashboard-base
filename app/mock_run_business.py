from sqlalchemy import select

from app.database import database
from app.mock_browser import run_browser_step
from app.mock_catalog import mock_live_hostname
from app.mock_run_checks import checked_mock_invoice, invoice_download, live_version, publication_version, waiting
from app.mock_run_payment import pay_mock_invoice
from app.mock_run_state import owned_run_site, save_mock_step
from app.models import CustomerOrder, Domain, Invoice


def order_case(case):
    selected = case.report["initial"]
    run_browser_step(case.id, "order", publication_version(selected["build_id"], selected["publication"]))
    order = database.session.scalar(select(CustomerOrder).where(CustomerOrder.customer_id == case.customer_id))
    if order is None:
        raise ValueError("Ausdrücklich bestätigter Mock-Auftrag fehlt")
    save_mock_step(case, "INVOICE", order_id=order.id)


def inspect_case_invoice(case):
    _, _, _, customer = owned_run_site(case.id)
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == case.customer_id))
    waiting(invoice is not None and case.invoice_id == invoice.id, "INVOICE", {"order_id": case.report["order_id"]})
    invoice = checked_mock_invoice(case)
    delivery = case.report.get("invoice_delivery")
    waiting(bool(delivery and delivery["status"] == "MOCKED"), "MAIL", {"template": "INVOICE", "invoice_id": invoice.id})
    digest = invoice_download(case, customer)
    save_mock_step(case, "PAYMENT", invoice_download_sha256=digest)


def pay_case(case):
    identifier = pay_mock_invoice(case.id)
    save_mock_step(case, "DOMAIN", matched_payment_id=identifier)


def configure_case_domain(case):
    selected = case.report["initial"]
    run_browser_step(case.id, "domain", publication_version(selected["build_id"], selected["publication"]))
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == case.customer_id))
    if not domain or domain.hostname != mock_live_hostname(case.slug) or not domain.dns_ready:
        raise ValueError("Die tatsächliche DNS-Prüfung der Mock-Domain ist nicht bestätigt")
    save_mock_step(case, "LIVE", domain_id=domain.id, dns_checked_at=domain.dns_checked_at.isoformat())


def inspect_case_live(case, updated=False):
    selected = case.report["updated" if updated else "initial"]
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == case.customer_id))
    waiting(
        live_version(case, selected["publication"]), "PUBLISH", {"domain_id": domain.id, "generation": domain.publish_generation} if domain else {}
    )
    proof = run_browser_step(case.id, "updated-live" if updated else "live", publication_version(selected["build_id"], selected["publication"]))
    if updated:
        stage = "RETIRE_PREVIEW" if case.slug == "target-mock-site-01" else "COMPLETE"
        save_mock_step(case, stage, complete=stage == "COMPLETE", updated_live_task_id=proof["id"])
    else:
        save_mock_step(case, "UPDATE", initial_live_task_id=proof["id"])
