import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

from flask import g

from app.database import database
from app.domain_artifact import prepare_domain_artifact
from app.domain_requests import domain_record, domain_record_text, request_domain_publish
from app.models import CustomerOrder, Domain, HostingReservation, Invoice, Job
from app.payment_reconciliation import match_payments
from app.queue import claim
from integration.hosting_fixtures import measured_server
from integration.payment_fixtures import booked_transaction
from integration.preview_fixtures import ready_preview


def ready_domain(case):
    preview = ready_preview(case)
    response = case.client.post("/portal/accept", data={"confirmation_token": preview.token, "confirmed": "true", "csrf_token": preview.csrf})
    case.assertEqual(response.status_code, 200)
    document = b"Own isolated immutable invoice"
    order = CustomerOrder(
        customer_id=preview.customer.id, billing={"company_name": "Own isolated"}, terms_version="own-1", terms_text="Own isolated terms"
    )
    invoice = Invoice(
        customer_id=preview.customer.id,
        reference="SW-2026-0000001",
        document=document,
        document_sha256=hashlib.sha256(document).hexdigest(),
        snapshot={"reference": "SW-2026-0000001", "gross_amount": "150.00"},
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    database.session.add_all([order, invoice])
    database.session.commit()
    booked_transaction(1)
    match_payments({})
    case.assertEqual((invoice.status, invoice.received_amount), ("PAID", Decimal("150.00")))
    server = measured_server(identifier="server1")
    domain = Domain(
        id=1000000000 + secrets.randbelow(1000000),
        customer_id=preview.customer.id,
        hostname="own-domain.example.org",
        dns_ready=True,
        dns_checked_at=datetime.now(UTC),
        dns_result={"status": "PASSED"},
    )
    database.session.add(domain)
    database.session.flush()
    job = request_domain_publish(preview.customer, domain)
    database.session.commit()
    case.assertIsNotNone(job)
    job = database.session.get(Job, job)
    payload = dict(job.payload)
    prepare_domain_artifact(payload)
    domain.publish_commit = "c" * 40
    database.session.commit()
    reservation = database.session.query(HostingReservation).filter_by(customer_id=preview.customer.id).one()
    record = domain_record(
        domain.publish_generation, domain.publish_request["intent"], domain.publish_request["artifact"], domain.publish_request["capacity"]
    )
    proof = record["capacity"]["authorization"]
    digest = hashlib.sha256(domain_record_text(record).encode()).hexdigest()
    return SimpleNamespace(
        preview=preview,
        customer=preview.customer,
        domain=domain,
        server=server,
        reservation=reservation,
        invoice=invoice,
        job=job,
        payload=payload,
        record=record,
        proof=proof,
        digest=digest,
    )


def authorization_url(selected, proof=None, digest=None, identifier=None):
    reservation = selected.reservation.id if identifier is None else identifier
    proof = selected.proof if proof is None else proof
    digest = selected.digest if digest is None else digest
    return f"/api/hosting-reservations/{reservation}/authorize?proof={proof}&record_sha256={digest}"


def claim_domain(case, selected):
    for job in database.session.query(Job).filter_by(kind="MAIL"):
        job.available_at = datetime.now(UTC) + timedelta(days=1)
    database.session.commit()
    envelope = claim()
    case.assertEqual((envelope["id"], envelope["kind"]), (selected.job.id, "PUBLISH"))
    g.job_envelope = envelope
    case.addCleanup(lambda: g.pop("job_envelope", None))
    return envelope
