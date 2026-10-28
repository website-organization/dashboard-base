import re
from datetime import UTC, datetime

from sqlalchemy import select

from app.database import database
from app.models import Customer, Domain
from app.website_publication import PublicationUnavailable, publication_root, publication_source


def pinned_publication(snapshot):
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
    site = publication_root() / slug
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
