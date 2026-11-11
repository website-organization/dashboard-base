from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from flask import g

from app.database import database
from app.mail_delivery import deliver_mail
from app.mail_errors import MailProviderError
from app.mail_prepare import prepare_delivery
from app.models import Job
from app.queue import claim, finish
from integration.mail_provider import ControlledGmailProvider
from integration.order_fixtures import order_configuration
from integration.preview_fixtures import ready_preview


def prepared_mail(case):
    preview = ready_preview(case)
    billing, offer = order_configuration()
    case.assertIsNone(case.application.config["GMAIL_CREDENTIALS_FILE"])
    provider = ControlledGmailProvider()
    boundary = ExitStack()
    case.addCleanup(boundary.close)
    for module in ["app.mail_delivery", "app.mail_recovery"]:
        boundary.enter_context(patch(module + ".GmailClient", return_value=provider))
    customer = preview.customer
    payload = {"template": "PREVIEW", "customer_id": customer.id}
    key = "preview:" + customer.id
    delivery = prepare_delivery(payload, key, customer, provider)
    job = database.session.query(Job).filter_by(kind="MAIL", payload=payload).one()
    return SimpleNamespace(
        preview=preview, customer=customer, payload=payload, key=key, delivery=delivery, provider=provider, job=job, billing=billing, offer=offer
    )


def uncertain_mail(case):
    selected = prepared_mail(case)
    envelope = claim()
    case.assertEqual((envelope["kind"], envelope["id"]), ("MAIL", selected.job.id))
    g.job_envelope = envelope
    try:
        with patch.object(selected.provider, "send_draft", side_effect=MailProviderError(503)), case.assertRaises(MailProviderError) as failure:
            deliver_mail(selected.payload)
        finish(envelope, failure.exception)
    finally:
        g.pop("job_envelope", None)
    case.assertEqual(selected.delivery.status, "UNCERTAIN")
    return selected
