import hashlib
import http.client

from sqlalchemy import select

from app.database import database
from app.job_deferred import JobDeferred
from app.models import Customer, Domain, Invoice, Job
from app.payment_matching import invoice_problem


def waiting(condition, kind=None, payload=None, failure_reason=None):
    if condition:
        return
    if kind and database.session.scalar(select(Job.id).where(Job.kind == kind, Job.payload == payload, Job.status == "FAILED")):
        raise ValueError(failure_reason or "Zugeordneter Geschäftsauftrag ist fehlgeschlagen")
    database.session.rollback()
    raise JobDeferred("MOCK_SCENARIO_PENDING", 5)


def publication_version(build_id, publication):
    return f"{build_id}:{publication['commit']}:{publication['sequence']}"


def live_version(case, publication):
    customer = database.session.get(Customer, case.customer_id)
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == case.customer_id))
    return bool(
        customer
        and customer.live
        and domain
        and domain.tls_ready
        and domain.publish_state == "LIVE"
        and domain.active_publication
        and all(domain.active_publication.get(key) == publication.get(key) for key in ("slug", "commit", "sequence", "source_tree"))
    )


def checked_mock_invoice(case):
    invoice = database.session.get(Invoice, case.invoice_id) if case.invoice_id else None
    if not invoice or invoice.customer_id != case.customer_id or invoice_problem(invoice):
        raise ValueError("Eigene unveränderte Mock-Rechnung fehlt")
    return invoice


def invoice_download(case, customer):
    invoice = checked_mock_invoice(case)
    connection = http.client.HTTPSConnection("kunden.bievjucs-websites.de", timeout=25)
    try:
        connection.request("GET", f"/customer/{customer.access_code}/invoice.pdf")
        response = connection.getresponse()
        content = response.read(8 * 1024 * 1024 + 1)
        if response.status != 200 or len(content) > 8 * 1024 * 1024 or hashlib.sha256(content).hexdigest() != invoice.document_sha256:
            raise ValueError("Tatsächlicher Rechnungsdownload stimmt nicht mit dem erzeugten PDF überein")
    finally:
        connection.close()
    return invoice.document_sha256
