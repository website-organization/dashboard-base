import hashlib
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.build_progress import check_job_lease
from app.database import database
from app.demo_access import demo_accessible
from app.domain_publication import live_publication
from app.models import AuditLog, Customer, Domain, Invoice, WebsiteHealth
from app.payment_coverage import domain_payment
from app.preview_address import preview_url
from app.preview_health_access import health_authorization
from app.site_health_process import collect_site_health
from app.website_publication import PublicationUnavailable, published_website

failure_messages = {
    "HTTP_REDIRECT_FAILED": "HTTP leitet nicht auf die HTTPS-Startseite derselben Domain weiter.",
    "HTTPS_CONTENT_FAILED": "HTTPS liefert keine erreichbare HTML-Startseite mit gültigem TLS.",
    "PREVIEW_AUTH_FAILED": "Die Vorschau fordert ohne Zugangsdaten keine Anmeldung an.",
    "TIMEOUT": "Die Website-Prüfung hat das Zeitlimit überschritten.",
    "CHECK_UNAVAILABLE": "Die Website-Prüfung konnte nicht ausgeführt werden.",
    "PUBLICATION_CHANGED": "Während der Prüfung wurde eine andere Website-Version veröffentlicht.",
    "DOMAIN_ACCESS_MISMATCH": "Der Zugriff auf die Produktivdomain entspricht nicht dem erwarteten Freigabestand.",
    "DOMAIN_ROUTE_MISMATCH": "Die Produktivdomain liefert nicht die exakt freigegebene Website-Version.",
}


class HealthAlreadyRunning(RuntimeError):
    pass


def production_url(customer, domain, invoice):
    if not (
        customer and customer.live and domain and domain.dns_ready and domain.tls_ready and domain.active_publication and domain_payment(customer)
    ):
        return None
    return "https://" + domain.hostname


def production_address(slug):
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
    domain = database.session.scalar(select(Domain).where(Domain.customer_id == customer.id)) if customer else None
    invoice = database.session.scalar(select(Invoice).where(Invoice.customer_id == customer.id)) if customer else None
    return production_url(customer, domain, invoice)


@contextmanager
def health_lock(slug):
    identifier = int.from_bytes(hashlib.sha256(slug.encode()).digest()[:4], "big") & 0x7FFFFFFF
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805121, :identifier)"), {"identifier": identifier})
        connection.commit()
        if not acquired:
            raise HealthAlreadyRunning("Website-Prüfung läuft bereits")
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805121, :identifier)"), {"identifier": identifier})
                connection.commit()
            except Exception:
                connection.invalidate()
                raise


def health_record(record, publication, expected_url=None):
    if record is None:
        return {"status": "NEVER", "checked_at": None, "url": None, "commit": None, "sequence": None, "stale": False, "failures": []}
    stale = not publication or record.commit_sha != publication["commit"] or record.release_sequence != publication["sequence"]
    stale = stale or expected_url is not None and record.url != expected_url
    now = datetime.now(UTC)
    stale = stale or not now - timedelta(hours=24) <= record.checked_at <= now
    return {
        "status": record.status,
        "checked_at": record.checked_at.astimezone(UTC).isoformat(),
        "url": record.url,
        "commit": record.commit_sha,
        "sequence": record.release_sequence,
        "stale": bool(stale),
        "failures": [failure_messages.get(code, "Website-Prüfung fehlgeschlagen.") for code in record.result.get("failures", [])],
    }


def perform_health(slug, mode="preview", actor_id=None):
    with health_lock(slug):
        if mode not in {"preview", "production"}:
            raise ValueError("Unbekannte Website-Prüfung")
        publication = live_publication(slug) if mode == "production" else published_website(slug)
        if not publication:
            raise PublicationUnavailable("Website ist noch nicht veröffentlicht")
        authorization = None
        url = preview_url(slug)
        if mode == "production":
            url = production_address(slug)
            if not url:
                raise PublicationUnavailable("Produktivdomain ist noch nicht freigeschaltet")
        else:
            customer = database.session.scalar(select(Customer).where(Customer.slug == slug))
            if not demo_accessible(customer, publication):
                raise PublicationUnavailable("Kundenzuordnung oder aktiver Demo-Zugang fehlt")
            authorization = health_authorization(customer, publication)
        database.session.rollback()
        result = collect_site_health(url, authorization)
        check_job_lease(lock=True)
        try:
            current = live_publication(slug) if mode == "production" else published_website(slug)
        except PublicationUnavailable:
            current = None
        if not current or (current["commit"], current["sequence"]) != (publication["commit"], publication["sequence"]):
            result = {**result, "status": "FAILED", "failures": [*result["failures"], "PUBLICATION_CHANGED"]}
        values = {
            "slug": slug,
            "mode": mode,
            "commit_sha": publication["commit"],
            "release_sequence": publication["sequence"],
            "url": url,
            "status": result["status"],
            "checked_at": datetime.now(UTC),
            "result": result,
        }
        statement = insert(WebsiteHealth).values(**values)
        database.session.execute(statement.on_conflict_do_update(index_elements=["slug", "mode"], set_=values))
        if actor_id is not None:
            database.session.add(AuditLog(actor_id=actor_id, action="CHECK_WEBSITE", entity=slug))
        database.session.commit()
        return database.session.scalar(select(WebsiteHealth).where(WebsiteHealth.slug == slug, WebsiteHealth.mode == mode))
