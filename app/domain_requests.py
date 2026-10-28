import hashlib
import hmac
import json
import re
from datetime import UTC, datetime

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.domain_state import domain_intent, domain_requirements
from app.hosting_allocation import ensure_customer_hosting
from app.models import Domain
from app.queue import enqueue


def domain_owner(customer_id):
    return hmac.new(current_app.config["DOMAIN_DEPLOYMENT_KEY"], ("owner:" + customer_id).encode(), hashlib.sha256).hexdigest()


def domain_record(generation, intent, artifact=None, capacity=None):
    if not intent["enabled"]:
        artifact = None
    elif (
        not isinstance(artifact, dict)
        or set(artifact) != {"slug", "commit", "sequence", "source_tree", "archive_sha256"}
        or any(artifact.get(key) != intent["publication"].get(key) for key in ["slug", "commit", "sequence", "source_tree"])
        or not isinstance(artifact.get("archive_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", artifact["archive_sha256"])
    ):
        raise ValueError("Produktive Veröffentlichung benötigt genau das freigegebene Artefakt")
    record = {"version": 2, "generation": generation, "hostname": intent["hostname"], "enabled": intent["enabled"], "artifact": artifact}
    server = intent.get("hosting_server_id")
    if not server:
        if intent["enabled"]:
            raise ValueError("Aktive Produktivroute benötigt eine feste Hosting-Zuordnung")
        return record
    if intent["enabled"] and not capacity:
        raise ValueError("Aktive Produktivroute benötigt eine Kapazitätsfreigabe")
    return {**record, "version": 3, "server_id": server, "capacity": capacity if intent["enabled"] else None}


def domain_record_text(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def domain_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Domainobjekt enthält doppelte Felder")
    return result


def request_domain_publish(customer, domain, force=False):
    database.session.flush()
    allocated = ensure_customer_hosting(customer, domain)
    if not allocated and customer.live and domain.active_publication:
        domain.publish_state = "WAITING_CAPACITY"
        return None
    state, publication = domain_requirements(customer, domain)
    intent = domain_intent(customer, domain, state, publication)
    previous = (domain.publish_request or {}).get("intent")
    if not intent["enabled"]:
        customer.live, domain.tls_ready = False, False
        domain.publish_state = state
    if previous == intent and not force and not (allocated and state == "READY" and domain.publish_state == "WAITING_CAPACITY"):
        return None
    domain.publish_generation += 1
    domain.publish_request = {"intent": intent, "started_at": datetime.now(UTC).isoformat(), "waiting_for": state}
    domain.publish_state = "QUEUED" if intent["enabled"] else state
    domain.publish_commit, domain.publish_receipt, domain.publish_error = None, None, None
    if state == "WAITING_CAPACITY":
        domain.publish_error = "HOSTING_CAPACITY_UNAVAILABLE"
    if not intent["enabled"] or not customer.live:
        domain.tls_ready, customer.live = False, False
    return enqueue(
        "PUBLISH", f"domain-publish:{domain.id}:{domain.publish_generation}", {"domain_id": domain.id, "generation": domain.publish_generation}
    )


def request_customer_domain(customer):
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id).with_for_update())
    if domain:
        request_domain_publish(customer, domain)
