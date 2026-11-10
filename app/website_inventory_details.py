from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.demo_access import demo_accessible
from app.models import CustomerSubscription, Job
from app.preview_address import preview_url
from app.website_health import health_record


def website_inventory_details(slug, customer, target, domain, publication, live_version, health, live):
    preview = preview_url(slug)
    subscription = database.session.get(CustomerSubscription, customer.id) if customer else None
    paid_until = subscription.paid_until if subscription else None
    now = datetime.now(UTC)
    preview_available = bool(customer and not customer.demo_retired_at and demo_accessible(customer, publication))
    production_available = bool(live and live_version and domain and domain.publish_state == "LIVE" and paid_until and paid_until > now)
    preview_health = health_record(health.get((slug, "preview")), publication, preview)
    production_health = health_record(health.get((slug, "production")), live_version, "https://" + domain.hostname if domain else "")
    dominant = "production" if live else "preview"
    selected = production_health if live else preview_health
    deletion = None
    if customer:
        query = select(Job).where(
            Job.kind == "DEMO_CLEANUP", Job.payload["customer_id"].astext == customer.id, Job.payload["reason"].astext == "ADMIN"
        )
        if publication:
            query = query.where(
                Job.payload["publication"]["commit"].astext == publication["commit"],
                Job.payload["publication"]["sequence"].as_integer() == publication["sequence"],
            )
        deletion = database.session.scalar(query.order_by(Job.id.desc()).limit(1))
    return {
        "source_preserved_on_delete": bool(customer and customer.live or domain and domain.active_publication),
        "preview_delete_job_id": deletion.id if deletion else None,
        "preview_delete_status": deletion.status if deletion else None,
        "target_id": target.id if target else None,
        "source_url": target.url if target else None,
        "preview_available": preview_available,
        "production_available": production_available,
        "preview_health": preview_health,
        "production_health": production_health,
        "preview_commit": publication["commit"] if publication else None,
        "preview_sequence": publication["sequence"] if publication else None,
        "subscription_until": paid_until.isoformat() if paid_until else None,
        "health": selected,
        "health_mode": dominant,
        "last_health_mode": dominant if selected["checked_at"] else None,
    }
