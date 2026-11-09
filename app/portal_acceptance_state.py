import hashlib
import json

from sqlalchemy import select

from app.database import database
from app.domain_publication import pinned_publication
from app.models import PortalAcceptance
from app.preview_approval_state import latest_build
from app.preview_requirements import matches_publication
from app.website_artifact import export_publication
from app.website_publication import PublicationUnavailable


def acceptance_digest(customer_id, build_id, publication, artifact):
    record = {"customer_id": customer_id, "build_id": build_id, "publication": publication, "artifact": artifact}
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def latest_acceptance(customer):
    return database.session.scalar(select(PortalAcceptance).where(PortalAcceptance.customer_id == customer.id).order_by(PortalAcceptance.id.desc()))


def valid_acceptance(record):
    return bool(
        record
        and isinstance(record.publication, dict)
        and isinstance(record.artifact, dict)
        and record.content_sha256 == acceptance_digest(record.customer_id, record.build_id, record.publication, record.artifact)
    )


def accepted_publication(customer):
    record = latest_acceptance(customer)
    if not valid_acceptance(record) or record.publication.get("slug") != customer.slug:
        return None
    publication = pinned_publication(record.publication, preview=True)
    if export_publication(publication) != record.artifact:
        raise PublicationUnavailable("Angenommenes Website-Paket stimmt nicht mit dem gespeicherten Nachweis überein")
    return publication


def ordering_ready(customer):
    try:
        return accepted_publication(customer) is not None
    except (PublicationUnavailable, OSError, ValueError):
        return False


def preview_closed(customer, publication):
    record = latest_acceptance(customer)
    if record is None:
        return False
    if not valid_acceptance(record):
        return True
    selected = record.publication
    if selected.get("source_tree") and selected["source_tree"] == publication.get("source_tree"):
        return True
    build = latest_build(customer)
    return not build or build.id <= record.build_id or build.status != "PUSHED" or not matches_publication(build, publication)
