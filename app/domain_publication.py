import re
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.hosting_paths import hosting_root
from app.models import Customer, Domain, HostingServer
from app.website_publication import PublicationUnavailable, publication_root, publication_source


def production_root(slug=None):
    location = current_app.config.get("WEBSITE_PRODUCTION_STORAGE_DIRECTORY")
    customer = database.session.scalar(select(Customer).where(Customer.slug == slug)) if slug else None
    if customer and customer.hosting_server_id:
        server = database.session.get(HostingServer, customer.hosting_server_id)
        if not server or server.role != "PRODUCTION":
            raise PublicationUnavailable("Zugeordneter produktiver Hosting-Server fehlt")
        try:
            location = hosting_root(server) / "production-websites"
        except ValueError as error:
            raise PublicationUnavailable(str(error)) from None
    if not location:
        raise PublicationUnavailable("Produktiver Veröffentlichungsspeicher ist nicht konfiguriert")
    root = Path(location)
    if root.is_symlink() or not root.is_dir():
        raise PublicationUnavailable("Produktiver Veröffentlichungsspeicher ist nicht verfügbar")
    return root


def pinned_publication(snapshot, *, preview=False):
    if not isinstance(snapshot, dict):
        raise PublicationUnavailable("Produktive Website-Version fehlt")
    slug, commit, sequence = snapshot.get("slug"), snapshot.get("commit"), snapshot.get("sequence")
    if (
        not isinstance(slug, str)
        or len(slug) > 80
        or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
        or not isinstance(commit, str)
        or not re.fullmatch(r"[0-9a-f]{40}", commit)
        or type(sequence) is not int
        or not 0 <= sequence <= 999999999999
    ):
        raise PublicationUnavailable("Produktive Website-Version ist ungültig")
    site = (publication_root() if preview else production_root(slug)) / slug
    releases = site / "releases"
    release = releases / f"{sequence:012d}-{commit}"
    try:
        if site.is_symlink() or releases.is_symlink() or release.is_symlink() or not release.is_dir():
            raise PublicationUnavailable("Freigegebene Website-Version fehlt im Veröffentlichungsspeicher")
        index = release / "index.html"
        if index.is_symlink() or not index.is_file() or not index.stat().st_size:
            raise PublicationUnavailable("Freigegebene Website-Version hat keine gültige Einstiegsseite")
        source = publication_source(release, slug, commit, sequence)
        if source != snapshot.get("source_tree"):
            raise PublicationUnavailable("Veröffentlichungsnachweis der freigegebenen Website-Version wurde geändert")
        return {
            "slug": slug,
            "commit": commit,
            "sequence": sequence,
            "source_tree": source,
            "published_at": snapshot.get("published_at") or datetime.fromtimestamp(index.stat().st_mtime, UTC).isoformat(),
        }
    except OSError:
        raise PublicationUnavailable("Freigegebene Website-Version ist nicht lesbar") from None


def live_publication(slug):
    domain = database.session.scalar(select(Domain).join(Customer, Customer.id == Domain.customer_id).where(Customer.slug == slug))
    if not domain or not domain.active_publication:
        return None
    publication = pinned_publication(domain.active_publication)
    return publication if publication["slug"] == slug else None
