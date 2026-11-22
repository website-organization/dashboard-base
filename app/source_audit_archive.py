import hashlib
import json
import os
import re
import stat

from sqlalchemy import select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_capture_archive import capture_count_limit, capture_limit


def owned_audit_directory(directory, identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("Originalbrowser benötigt eine eigene Archivkennung")
    root = directory / (identifier + ".original")
    root.mkdir(mode=0o750, exist_ok=True)
    attributes = root.lstat()
    if not stat.S_ISDIR(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o750:
        raise ValueError("Originalbrowser benötigt ein geschütztes eigenes Archivverzeichnis")
    return root


def write_audit_file(path, content):
    if path.exists() or path.is_symlink():
        attributes = path.lstat()
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o640:
            raise ValueError("Originalbrowser-Archivdatei besitzt ungültige Zugriffsrechte")
        if attributes.st_size != len(content) or path.read_bytes() != content:
            raise ValueError("Originalbrowser-Archivdatei wurde nach ihrer Sicherung verändert")
        return
    pending = path.with_name(path.name + ".pending")
    if pending.exists() or pending.is_symlink():
        attributes = pending.lstat()
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o640:
            raise ValueError("Unterbrochene Originalbrowser-Sicherung enthält eine fremde Datei")
        pending.unlink()
    descriptor = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o640)
    try:
        with os.fdopen(descriptor, "wb") as output:
            os.fchmod(output.fileno(), 0o640)
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        try:
            os.link(pending, path, follow_symlinks=False)
        except FileExistsError:
            write_audit_file(path, content)
    finally:
        pending.unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def publish_original_archive(directory, identifier, build_id, digest):
    rows = database.session.scalars(
        select(WebsiteSourceResource)
        .where(WebsiteSourceResource.build_id == build_id, WebsiteSourceResource.source_sha256 == digest)
        .order_by(WebsiteSourceResource.resource_key)
        .execution_options(yield_per=16)
    )
    return publish_audit_rows(directory, identifier, digest, rows)


def publish_audit_rows(directory, identifier, digest, rows, models=None):
    root = owned_audit_directory(directory, identifier)
    entries, total = [], 0
    for row in rows:
        if len(entries) >= capture_count_limit or not re.fullmatch(r"[a-f0-9]{64}", row.sha256):
            raise ValueError("Originalbrowser-Archiv überschreitet seine Ressourcenmenge")
        model = (models or {}).get(row.url) == row.sha256
        maximum = (80 if model else 20) * 1024 * 1024
        if row.size != len(row.content) or not 0 <= row.size <= maximum or hashlib.sha256(row.content).hexdigest() != row.sha256:
            raise ValueError("Originalbrowser benötigt unveränderte gesicherte Originalantworten")
        total += row.size
        if total > capture_limit:
            raise ValueError("Originalbrowser-Archiv überschreitet seine Gesamtgröße")
        if model and not row.content.startswith(b"glTF\x02\x00\x00\x00"):
            raise ValueError("Originalbrowser benötigt den bestätigten glTF-2-Modellbestand")
        write_audit_file(root / (row.sha256 + ".body"), row.content)
        entries.append({name: getattr(row, name) for name in ["url", "final_url", "sha256", "size", "content_type"]})
    if not entries:
        raise ValueError("Originalbrowser benötigt einen vollständig gesicherten Originalbestand")
    content = json.dumps({"policy": 1, "source_sha256": digest, "resources": entries}, sort_keys=True, ensure_ascii=True).encode()
    if len(content) > 4 * 1024 * 1024:
        raise ValueError("Originalbrowser-Archivindex überschreitet seine Dateigrenze")
    write_audit_file(root / "index.json", content)
    return {"id": identifier, "sha256": hashlib.sha256(content).hexdigest(), "resources": len(entries), "bytes": total}


def release_original_archive(directory, identifier):
    path = directory / (identifier + ".original")
    if not path.exists() and not path.is_symlink():
        return
    root = owned_audit_directory(directory, identifier)
    files = list(root.iterdir())
    for file in files:
        attributes = file.lstat()
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o640:
            raise ValueError("Originalbrowser-Zwischenspeicher enthält eine fremde oder veränderte Datei")
        if not re.fullmatch(r"(?:index\.json|[a-f0-9]{64}\.body)(?:\.pending)?", file.name):
            raise ValueError("Originalbrowser-Zwischenspeicher enthält eine fremde Dateikennung")
    for file in files:
        file.unlink()
    root.rmdir()
