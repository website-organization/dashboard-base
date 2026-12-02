import json
import re

from app.preview_approval_state import latest_build
from app.website_publication import PublicationUnavailable, publication_root


def working_publication(slug):
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 80:
        return None
    from app.website_project_preview import live_project_publication

    if publication := live_project_publication(slug):
        return publication
    root = publication_root()
    site, metadata = root / slug, root / slug / "working.json"
    if site.is_symlink() or metadata.is_symlink():
        raise PublicationUnavailable("Arbeitsvorschau darf keine fremden Verknüpfungen verwenden")
    if not metadata.exists():
        return None
    if not metadata.is_file() or metadata.stat().st_size > 8192:
        raise PublicationUnavailable("Arbeitsvorschau-Metadaten sind ungültig")
    try:
        record = json.loads(metadata.read_text())
        if record["slug"] != slug or type(record["sequence"]) is not int or record["sequence"] != 0 or record["source_tree"] != record["commit"]:
            raise ValueError()
        if not re.fullmatch(r"[a-f0-9]{40}", record["commit"]) or not re.fullmatch(r"[a-f0-9]{64}", record["source_sha256"]):
            raise ValueError()
        if any(type(record[key]) is not int or not 0 < record[key] <= 2147483647 for key in ("build_id", "round")):
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        raise PublicationUnavailable("Arbeitsvorschau-Metadaten sind ungültig") from None
    release = site / "releases" / ("000000000000-" + record["commit"])
    if (site / "releases").is_symlink() or release.is_symlink() or (release / "index.html").is_symlink() or not (release / "index.html").is_file():
        raise PublicationUnavailable("Auslieferbare Arbeitsvorschau fehlt")
    return record


def working_candidate(customer):
    try:
        publication = working_publication(customer.slug)
        build = latest_build(customer)
        if not publication or not build or publication["build_id"] != build.id:
            return None
        return publication
    except (PublicationUnavailable, OSError, ValueError):
        return None
