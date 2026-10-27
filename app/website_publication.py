import re
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app


class PublicationUnavailable(RuntimeError):
    pass


def published_website(slug):
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 80:
        return None
    location = current_app.config.get("WEBSITE_STORAGE_DIRECTORY")
    if not location:
        raise PublicationUnavailable("Veröffentlichungsspeicher ist nicht konfiguriert")
    root = Path(location)
    if root.is_symlink() or not root.is_dir():
        raise PublicationUnavailable("Veröffentlichungsspeicher ist nicht verfügbar")
    site = root / slug
    if site.is_symlink():
        raise PublicationUnavailable("Veröffentlichte Website darf keine Verzeichnisverknüpfung sein")
    current = site / "current"
    for _ in range(3):
        try:
            before = current.lstat()
            if not current.is_symlink():
                raise PublicationUnavailable("Aktive Veröffentlichung benötigt eine versionierte Verknüpfung")
            target = current.readlink()
            if len(target.parts) != 2 or target.parts[0] != "releases" or not re.fullmatch(r"[0-9]{12}-[0-9a-f]{40}", target.parts[1]):
                raise PublicationUnavailable("Aktive Veröffentlichung hat kein gültiges Versionsziel")
            release = site / target
            if (site / "releases").is_symlink() or release.is_symlink() or not release.is_dir():
                raise PublicationUnavailable("Versioniertes Website-Artefakt fehlt")
            index = release / "index.html"
            if index.is_symlink() or not index.is_file():
                raise PublicationUnavailable("Veröffentlichte Website-Einstiegsseite fehlt")
            after = current.lstat()
            if (before.st_ino, before.st_mtime_ns) != (after.st_ino, after.st_mtime_ns):
                continue
            sequence, commit = target.parts[1].split("-", 1)
            return {
                "slug": slug,
                "commit": commit,
                "sequence": int(sequence),
                "published_at": datetime.fromtimestamp(after.st_mtime, UTC).isoformat(),
            }
        except FileNotFoundError:
            return None
        except OSError:
            raise PublicationUnavailable("Veröffentlichungsstand ist nicht lesbar") from None
    raise PublicationUnavailable("Veröffentlichungsstand wurde während des Lesens geändert")
