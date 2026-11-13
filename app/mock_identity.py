from flask import abort
from sqlalchemy import select

from app.database import database
from app.mock_catalog import all_mock_definitions, mock_live_hostname, mock_live_hostnames, mock_original_url
from app.models import MockSite


def mock_customer_slug(target):
    record = database.session.scalar(select(MockSite).where(MockSite.target_id == target.id))
    if record is None:
        return f"site-{target.id}"
    if record.slug not in all_mock_definitions or target.url != mock_original_url(record.slug):
        raise ValueError("Die Mock-Website stimmt nicht mit ihrer festen Originaladresse überein")
    return record.slug


def mock_domain_token(customer, hostname):
    if hostname not in mock_live_hostnames:
        return None
    record = database.session.get(MockSite, customer.slug)
    if not record or record.target_id != customer.target_id or hostname != mock_live_hostname(record.slug):
        abort(400, "Diese Testdomain gehört ausschließlich zur zugeordneten Mock-Website.")
    return record.verification_token
