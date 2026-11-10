import re
from contextlib import contextmanager
from datetime import UTC, datetime

from flask import g
from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.demo_access import preview_deadline
from app.domain_publication import live_publication
from app.models import Customer, Domain, Job, JobLog, Target, User, WebsiteHealth
from app.payment_coverage import domain_payment
from app.website_publication import PublicationUnavailable, published_website


class DemoRetirementChanged(RuntimeError):
    pass


def retirement_reason(customer, publication):
    if not customer or not publication:
        return None
    deadline = preview_deadline(customer, publication)
    if deadline and datetime.now(UTC) >= deadline:
        return "EXPIRED"
    if not domain_payment(customer):
        return None
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
    if not (customer.live and domain and domain.tls_ready and domain.dns_ready and domain.publish_state == "LIVE"):
        return None
    live = live_publication(customer.slug)
    if not live or not publication.get("source_tree") or live["source_tree"] != publication["source_tree"]:
        return None
    health = database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == customer.slug, WebsiteHealth.mode == "production"))
    if not health or health.status != "PASSED" or health.url != "https://" + domain.hostname:
        return None
    if (health.commit_sha, health.release_sequence) != (live["commit"], live["sequence"]):
        return None
    return "LIVE"


def retirement_payload(payload):
    if not isinstance(payload, dict) or set(payload) != {"customer_id", "publication", "reason", "operation", "state"}:
        raise ValueError("Eindeutiger Demo-Bereinigungsauftrag erforderlich")
    if not isinstance(payload["customer_id"], str) or not re.fullmatch(r"[A-Za-z0-9_-]{8}", payload["customer_id"]):
        raise ValueError("Interne Kundenzuordnung fehlt")
    if not isinstance(payload["operation"], str) or not re.fullmatch(r"[0-9a-f]{32}", payload["operation"]):
        raise ValueError("Persistente Bereinigungskennung fehlt")
    if not isinstance(payload["reason"], str) or payload["reason"] not in {"EXPIRED", "LIVE", "ADMIN"} or not isinstance(payload["state"], dict):
        raise ValueError("Ungültiger Bereinigungszustand")
    version = payload["publication"]
    if not isinstance(version, dict) or set(version) != {"slug", "commit", "sequence", "source_tree", "published_at"}:
        raise ValueError("Konkrete Vorschauversion erforderlich")
    if not isinstance(version["slug"], str) or len(version["slug"]) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", version["slug"]):
        raise ValueError("Ungültiger Vorschau-Slug")
    if not isinstance(version["commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", version["commit"]):
        raise ValueError("Ungültige Vorschauversion")
    if type(version["sequence"]) is not int or not 0 <= version["sequence"] <= 999999999999:
        raise ValueError("Ungültige Veröffentlichungsfolge")
    if version["source_tree"] is not None and (
        not isinstance(version["source_tree"], str) or not re.fullmatch(r"[0-9a-f]{40}", version["source_tree"])
    ):
        raise ValueError("Ungültige Quellversion")
    return payload


def retirement_context(payload):
    retirement_payload(payload)
    customer = database.session.get(Customer, payload["customer_id"])
    if not customer or customer.slug != payload["publication"]["slug"]:
        raise DemoRetirementChanged()
    current = published_website(customer.slug)
    if current and any(current[field] != payload["publication"][field] for field in ["slug", "commit", "sequence", "source_tree"]):
        raise DemoRetirementChanged()
    if payload["reason"] == "ADMIN":
        identifier = payload["state"].get("requested_by")
        actor = database.session.get(User, identifier) if type(identifier) is int else None
        if not actor or actor.role != "ADMIN":
            raise DemoRetirementChanged()
    elif retirement_reason(customer, payload["publication"]) != payload["reason"]:
        raise DemoRetirementChanged()
    return customer


def save_retirement(stage, **values):
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    payload = retirement_payload(dict(job.payload))
    payload["state"] = {**payload["state"], **values, "stage": stage}
    job.payload = payload
    database.session.add(JobLog(job_id=job.id, event="DEMO:" + stage))
    database.session.commit()
    return payload


@contextmanager
def retirement_guard(payload, source=False):
    try:
        target = database.session.scalar(select(Customer.target_id).where(Customer.id == payload["customer_id"]))
        database.session.execute(select(Target).where(Target.id == target).with_for_update())
        database.session.execute(select(Customer).where(Customer.id == payload["customer_id"]).with_for_update())
        database.session.expire_all()
        customer = retirement_context(payload)
        domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
        if source and (payload["reason"] not in {"EXPIRED", "ADMIN"} or customer.live or domain and domain.active_publication):
            raise DemoRetirementChanged()
        check_job_lease(lock=True)
        yield customer
        check_job_lease(lock=True)
        database.session.commit()
    except BaseException:
        database.session.rollback()
        raise


def retirement_authorized(operation):
    job = database.session.scalar(select(Job).where(Job.kind == "DEMO_CLEANUP", Job.payload["operation"].astext == operation))
    if not job or job.status not in {"PENDING", "RUNNING"}:
        return False
    try:
        retirement_context(job.payload)
        return bool(job.payload["state"].get("dispatch_started_at"))
    except (DemoRetirementChanged, PublicationUnavailable, ValueError):
        return False
