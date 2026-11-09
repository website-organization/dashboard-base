import json
import re
from datetime import UTC, datetime
from pathlib import Path

from flask import current_app

from app.mock_catalog import mock_original_slugs


class PublicationUnavailable(RuntimeError):
    pass


def publication_root():
    location = current_app.config.get("WEBSITE_STORAGE_DIRECTORY")
    if not location:
        raise PublicationUnavailable("Veröffentlichungsspeicher ist nicht konfiguriert")
    root = Path(location)
    if root.is_symlink() or not root.is_dir():
        raise PublicationUnavailable("Veröffentlichungsspeicher ist nicht verfügbar")
    return root


def publication_slugs():
    names = []
    try:
        for path in publication_root().iterdir():
            if path.name in mock_original_slugs:
                continue
            if len(path.name) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", path.name):
                continue
            current = path / "current"
            if path.is_symlink() or path.is_dir() and (current.is_symlink() or current.exists()):
                names.append(path.name)
    except OSError:
        raise PublicationUnavailable("Website-Veröffentlichungen sind nicht lesbar") from None
    return names


def publication_source(release, slug, commit, sequence):
    path = release / ".website-release.json"
    if path.is_symlink():
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis ist ungültig")
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 4096:
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis ist ungültig")
    try:
        record = json.loads(path.read_text())
    except (ValueError, UnicodeError):
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis ist nicht lesbar") from None
    if not isinstance(record, dict):
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis ist kein Objekt")
    if type(record.get("version")) is not int or type(record.get("sequence")) is not int:
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis hat keine gültige Version")
    expected = {"version": 1, "slug": slug, "commit": commit, "sequence": sequence, "source_tree": record.get("source_tree")}
    if record != expected or not isinstance(record.get("source_tree"), str) or not re.fullmatch(r"[0-9a-f]{40}", record["source_tree"]):
        raise PublicationUnavailable("Website-Veröffentlichungsnachweis gehört nicht zum aktiven Artefakt")
    return record["source_tree"]


def published_website(slug):
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or len(slug) > 80:
        return None
    root = publication_root()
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
                "source_tree": publication_source(release, slug, commit, int(sequence)),
            }
        except FileNotFoundError:
            return None
        except OSError:
            raise PublicationUnavailable("Veröffentlichungsstand ist nicht lesbar") from None
    raise PublicationUnavailable("Veröffentlichungsstand wurde während des Lesens geändert")
