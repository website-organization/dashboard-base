from datetime import UTC, datetime
from secrets import token_urlsafe

from flask import abort, current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.customer_offer import load_customer
from app.database import database
from app.domain_dns import inspect_domain_dns
from app.domain_names import domain_hostname
from app.domain_requests import request_domain_publish
from app.domain_state import domain_payment
from app.domain_tokens import domain_form_token, verify_domain_form
from app.hosting_allocation import customer_hosting_addresses, ensure_customer_hosting
from app.interactive_access import guard_interactive_business
from app.mock_identity import mock_domain_token
from app.models import AuditLog, CustomerOrder, Domain


def domain_context(customer_id, locked=False):
    customer = load_customer(customer_id, locked=locked)
    if database.session.scalar(select(CustomerOrder.id).where(CustomerOrder.customer_id == customer.id)) is None:
        abort(409, "Die Domain kann nach der verbindlichen Bestellung eingerichtet werden")
    query = select(Domain).where(Domain.customer_id == customer.id)
    domain = database.session.scalar(query.with_for_update() if locked else query)
    return customer, domain


def domain_details(customer_id):
    customer, domain = domain_context(customer_id)
    hostname = domain.hostname if domain else None
    token = domain.verification_token if domain else None
    version = domain.version if domain else 0
    ipv4, ipv6 = customer_hosting_addresses(customer)
    return {
        "hostname": hostname,
        "version": version,
        "confirmation_token": domain_form_token(customer_id, version),
        "payment_confirmed": domain_payment(customer),
        "dns_ready": bool(domain and domain.dns_ready),
        "tls_ready": bool(domain and domain.tls_ready),
        "live": customer.live,
        "publication_status": domain.publish_state if domain else "NOT_REQUESTED",
        "publication_error": "Die Freischaltung konnte nicht abgeschlossen werden. Der Auftrag muss geprüft werden."
        if domain and domain.publish_state == "FAILED"
        else None,
        "tls_checked_at": domain.tls_checked_at.isoformat() if domain and domain.tls_checked_at else None,
        "checked_at": domain.dns_checked_at.isoformat() if domain and domain.dns_checked_at else None,
        "result": domain.dns_result if domain else None,
        "ipv4": ipv4,
        "ipv6": ipv6,
        "verification_name": "_website-verification." + hostname if hostname else None,
        "verification_value": "website-project=" + token if token else None,
    }


def configure_domain(customer_id, value):
    verify_domain_form(customer_id, value)
    guard_interactive_business(load_customer(customer_id))
    if value.get("confirmed") is not True:
        abort(400, "Domainzuordnung ausdrücklich bestätigen")
    try:
        hostname = domain_hostname(value.get("hostname"))
    except ValueError as error:
        abort(400, str(error))
    customer, domain = domain_context(customer_id, locked=True)
    verification = mock_domain_token(customer, hostname)
    if value["version"] != (domain.version if domain else 0):
        abort(409, "Domain wurde inzwischen geändert; bitte neu laden")
    if domain and domain.hostname == hostname:
        database.session.rollback()
        return
    if database.session.scalar(select(Domain.id).where(Domain.hostname == hostname)) is not None:
        abort(409, "Domain ist bereits zugeordnet")
    if domain is None:
        domain = Domain(customer_id=customer.id, hostname=hostname, verification_token=verification or token_urlsafe(32))
        database.session.add(domain)
    else:
        domain.hostname, domain.verification_token = hostname, verification or token_urlsafe(32)
        domain.version += 1
        domain.dns_ready, domain.tls_ready, domain.dns_checked_at, domain.dns_result = False, False, None, None
        domain.tls_checked_at = None
    database.session.add(AuditLog(action="CUSTOMER_DOMAIN_CONFIGURED", entity=f"customer:{customer.id}"))
    try:
        request_domain_publish(customer, domain)
        database.session.commit()
    except IntegrityError:
        database.session.rollback()
        abort(409, "Domain ist bereits zugeordnet oder wurde inzwischen geändert")


def check_domain(customer_id, value):
    verify_domain_form(customer_id, value)
    guard_interactive_business(load_customer(customer_id))
    customer, domain = domain_context(customer_id, locked=True)
    if not domain or domain.version != value["version"]:
        abort(409, "Aktuelle Domainzuordnung fehlt; bitte neu laden")
    if not domain_payment(customer):
        abort(409, "DNS-Prüfung und Freischaltung folgen nach bestätigter Zahlung")
    if not ensure_customer_hosting(customer, domain):
        request_domain_publish(customer, domain)
        database.session.commit()
        abort(409, "Für diese Veröffentlichung ist derzeit keine bestätigte Hosting-Kapazität verfügbar")
    ipv4, ipv6 = customer_hosting_addresses(customer)
    if not ipv4:
        abort(409, "Die Veröffentlichung wartet auf einen geeigneten Hosting-Server")
    database.session.commit()
    hostname, token = domain.hostname, domain.verification_token
    version = domain.version
    database.session.rollback()
    result = inspect_domain_dns(
        hostname,
        token,
        ipv4,
        ipv6,
        current_app.config["WEBSITE_DNS_RESOLVERS"],
        current_app.config.get("WEBSITE_DNS_PORT", 53),
    )
    customer, domain = domain_context(customer_id, locked=True)
    if not domain or (domain.hostname, domain.verification_token, domain.version) != (hostname, token, version):
        abort(409, "Domain wurde während der Prüfung geändert; bitte neu laden")
    if not domain_payment(customer):
        abort(409, "Zahlungsbestätigung wurde während der Prüfung geändert")
    domain.dns_result, domain.dns_checked_at = result, datetime.now(UTC)
    domain.dns_ready = result["status"] == "PASSED"
    domain.version += 1
    if not domain.dns_ready:
        domain.tls_ready, customer.live = False, False
    database.session.add(AuditLog(action="CUSTOMER_DOMAIN_DNS_" + result["status"], entity=f"customer:{customer.id}"))
    request_domain_publish(customer, domain, force=domain.publish_state == "FAILED")
    database.session.commit()
