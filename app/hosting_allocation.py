import stat

from sqlalchemy import select

from app.database import database
from app.domain_publication import pinned_publication, production_root
from app.hosting_capacity import HostingCapacityUnavailable
from app.hosting_reservation import reserve_hosting
from app.models import HostingServer
from app.website_publication import PublicationUnavailable, publication_root


def publication_source_directory(snapshot):
    try:
        publication = pinned_publication(snapshot, preview=True)
        root = publication_root()
    except PublicationUnavailable:
        publication = pinned_publication(snapshot)
        root = production_root(publication["slug"])
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    return publication, root / publication["slug"] / "releases" / release


def publication_bytes(snapshot):
    _, root = publication_source_directory(snapshot)
    size = 0
    for count, path in enumerate(root.rglob("*"), 1):
        metadata = path.lstat()
        if stat.S_ISREG(metadata.st_mode):
            size += metadata.st_size
        elif not stat.S_ISDIR(metadata.st_mode):
            raise PublicationUnavailable("Website-Artefakt enthält einen unzulässigen Dateityp")
        if count > 10000 or size > 256 * 1024 * 1024:
            raise PublicationUnavailable("Website-Artefakt überschreitet die Kapazitätsprüfgrenze")
    if not size:
        raise PublicationUnavailable("Freigegebenes Website-Artefakt fehlt oder ist leer")
    return size


def ensure_customer_hosting(customer, domain):
    from app.domain_state import domain_candidate
    from app.payment_coverage import domain_payment

    if not domain_payment(customer):
        return True
    publication = domain_candidate(customer, domain)
    if publication is None:
        return True
    try:
        reserve_hosting(customer.id, publication, publication_bytes(publication))
    except HostingCapacityUnavailable:
        domain.publish_error = "HOSTING_CAPACITY_UNAVAILABLE"
        return False
    except (PublicationUnavailable, OSError):
        domain.publish_error = "HOSTING_ARTIFACT_UNAVAILABLE"
        return False
    if domain.publish_error in {"HOSTING_CAPACITY_UNAVAILABLE", "HOSTING_ARTIFACT_UNAVAILABLE"}:
        domain.publish_error = None
    return True


def customer_hosting_addresses(customer):
    server = database.session.get(HostingServer, customer.hosting_server_id) if customer.hosting_server_id else None
    return ([server.ipv4], []) if server and server.role == "PRODUCTION" else ([], [])


def hosting_version(customer):
    return database.session.scalar(select(HostingServer.version).where(HostingServer.id == customer.hosting_server_id))
