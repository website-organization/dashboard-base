from datetime import UTC, datetime

from flask import g
from sqlalchemy import select

from app.build_progress import check_job_lease
from app.database import database
from app.demo_retirement import DemoRetirementChanged, retirement_context, retirement_payload, save_retirement
from app.demo_source_cleanup import delete_expired_source
from app.demo_workflow import retirement_workflow
from app.models import Customer, Domain, Job
from app.website_publication import PublicationUnavailable, publication_root, published_website


def retire_demo(payload):
    retirement_payload(payload)
    check_job_lease()
    job = database.session.get(Job, g.job_envelope["id"])
    payload = retirement_payload(dict(job.payload))
    changed = False
    try:
        retirement_context(payload)
    except DemoRetirementChanged:
        changed = True
    database.session.rollback()
    if not retirement_workflow(payload, cancel=changed):
        save_retirement("SUPERSEDED")
        return
    slug = payload["publication"]["slug"]
    current = published_website(slug)
    if current and any(current[key] != payload["publication"][key] for key in ["commit", "sequence", "source_tree"]):
        save_retirement("SUPERSEDED_AFTER_HOSTING")
        return
    if current or (publication_root() / slug).exists() or (publication_root() / slug).is_symlink():
        raise PublicationUnavailable("Vorschau-Löschworkflow hat die zugeordnete Veröffentlichung nicht entfernt")
    save_retirement("HOSTING_REMOVED")
    customer = database.session.get(Customer, payload["customer_id"])
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id))
    preserve = payload["reason"] == "LIVE" or customer.live or bool(domain and domain.active_publication)
    database.session.rollback()
    if not preserve:
        try:
            commit = delete_expired_source(payload)
            save_retirement("SOURCE_REMOVED", source_commit=commit or payload["state"].get("source_commit"))
        except DemoRetirementChanged:
            preserve = True
            save_retirement("SOURCE_PRESERVED")
    else:
        save_retirement("SOURCE_PRESERVED")
    check_job_lease(lock=True)
    customer = database.session.scalar(select(Customer).where(Customer.id == payload["customer_id"]).with_for_update())
    retired = datetime.fromisoformat(payload["state"]["retired_at"]) if payload["state"].get("retired_at") else datetime.now(UTC)
    customer.demo_retired_at = max(customer.demo_retired_at or retired, retired)
    if not published_website(slug):
        customer.preview_status = "RETIRED" if preserve or payload["reason"] == "ADMIN" else "EXPIRED"
    save_retirement("RETIRED", source_preserved=preserve, retired_at=retired.isoformat())
