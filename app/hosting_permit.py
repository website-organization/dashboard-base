import hashlib
import hmac
import json
import re

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.hosting_capacity import production_server, reserved_execution_ready
from app.hosting_record import valid_hosting_capacity
from app.models import Customer, Domain, HostingReservation, HostingServer, Job


def permit_signature(reservation, values):
    identity = {**values, "server_id": reservation.server_id, "release": reservation.release, "customer_id": reservation.customer_id}
    encoded = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(current_app.config["DOMAIN_DEPLOYMENT_KEY"], b"hosting-reservation-v1:" + encoded, hashlib.sha256).hexdigest()


def reservation_permit(reservation):
    server = database.session.get(HostingServer, reservation.server_id)
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == reservation.customer_id))
    if not domain:
        raise ValueError("Kapazitätsfreigabe benötigt eine konkrete Domainvorgabe")
    values = {
        "generation": domain.publish_generation,
        "reservation_id": reservation.id,
        "artifact_bytes": reservation.artifact_bytes,
        "reserved_bytes": reservation.reserved_bytes,
        "policy_version": 2,
        "server_version": server.version,
    }
    previous = (domain.publish_request or {}).get("capacity")
    if valid_hosting_capacity(previous) and all(previous.get(key) == value for key, value in values.items() if key != "policy_version"):
        signed = {key: value for key, value in previous.items() if key != "authorization"}
        if hmac.compare_digest(previous["authorization"], permit_signature(reservation, signed)):
            return previous
    return {**values, "authorization": permit_signature(reservation, values)}


def hosting_permit_authorized(identifier, proof, record_sha256):
    from app.domain_requests import domain_record, domain_record_text
    from app.domain_state import current_domain_dns, domain_intent, domain_requirements

    reservation = database.session.get(HostingReservation, identifier)
    if not reservation or reservation.state not in {"PENDING", "CONFIRMED"} or not isinstance(proof, str) or not re.fullmatch(r"[a-f0-9]{64}", proof):
        return False
    if not isinstance(record_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", record_sha256):
        return False
    server = database.session.get(HostingServer, reservation.server_id)
    if not production_server(server):
        return False
    customer = database.session.get(Customer, reservation.customer_id)
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == reservation.customer_id))
    if not customer or not domain or customer.hosting_server_id != server.id:
        return False
    capacity = reservation_permit(reservation)
    if not hmac.compare_digest(capacity["authorization"], proof):
        return False
    request = domain.publish_request or {}
    intent = request.get("intent")
    state, publication = domain_requirements(customer, domain)
    if state != "READY" or not current_domain_dns(domain) or intent != domain_intent(customer, domain, state, publication):
        return False
    if request.get("capacity") != capacity:
        return False
    if f"{publication['sequence']:012d}-{publication['commit']}" != reservation.release or publication["slug"] != customer.slug:
        return False
    try:
        record = domain_record(domain.publish_generation, intent, request.get("artifact"), request.get("capacity"))
    except ValueError:
        return False
    if not record["enabled"] or not domain.publish_commit or len(domain_record_text(record)) > 4096:
        return False
    if not hmac.compare_digest(hashlib.sha256(domain_record_text(record).encode()).hexdigest(), record_sha256):
        return False
    job = database.session.scalar(
        select(Job.id).where(
            Job.kind == "PUBLISH",
            Job.payload == {"domain_id": domain.id, "generation": domain.publish_generation},
            Job.status.in_(["PENDING", "RUNNING"]),
        )
    )
    return bool(job and reserved_execution_ready(server, reservation))
