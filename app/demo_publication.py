import re
from datetime import UTC, datetime

from app.website_publication import PublicationUnavailable, publication_root


def first_demo_publication(slug, publication):
    if not publication:
        return None
    path = publication_root() / slug / ".first-published-at"
    try:
        if path.is_symlink():
            raise ValueError()
        if path.exists():
            if not path.is_file() or path.stat().st_size > 100:
                raise ValueError()
            value = datetime.fromisoformat(path.read_text().strip())
            if value.tzinfo is None:
                raise ValueError()
            return value.astimezone(UTC)
        timestamps = [datetime.fromisoformat(publication["published_at"]).timestamp()]
        releases = path.parent / "releases"
        if releases.is_symlink():
            raise ValueError()
        for release in releases.iterdir():
            if re.fullmatch(r"\d{12}-[0-9a-f]{40}", release.name) and not release.is_symlink() and release.is_dir():
                entry = release / "index.html"
                if entry.is_file() and not entry.is_symlink():
                    timestamps.append(release.stat().st_mtime)
        return datetime.fromtimestamp(min(timestamps), UTC)
    except (OSError, ValueError, UnicodeError):
        raise PublicationUnavailable("Beginn der Demo-Veröffentlichung ist nicht verlässlich lesbar") from None
