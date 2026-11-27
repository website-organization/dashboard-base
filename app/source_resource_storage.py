from sqlalchemy import func, select
import re

from app.database import database
from app.models import WebsiteSourceResource
from app.source_archive_manifest import open_source_archive, source_archive_entries
from app.source_capture_archive import capture_limit


def store_original_resource(build_id, source_sha256, entry, content):
    saved = database.session.scalar(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == build_id,
            WebsiteSourceResource.source_sha256 == source_sha256,
            WebsiteSourceResource.resource_key == entry["key"],
        )
    )
    if saved:
        expected = (entry["url"], entry["final_url"], entry["sha256"], content, entry["bytes"], entry["content_type"])
        if (saved.url, saved.final_url, saved.sha256, saved.content, saved.size, saved.content_type) != expected:
            raise ValueError("Persistente Originalantwort wurde nach ihrer Sicherung verändert")
    else:
        database.session.add(
            WebsiteSourceResource(
                build_id=build_id,
                source_sha256=source_sha256,
                resource_key=entry["key"],
                url=entry["url"],
                final_url=entry["final_url"],
                content_type=entry["content_type"],
                sha256=entry["sha256"],
                size=entry["bytes"],
                content=content,
            )
        )


def check_original_storage_limit(build_id):
    database.session.flush()
    stored = database.session.scalar(select(func.coalesce(func.sum(WebsiteSourceResource.size), 0)).where(WebsiteSourceResource.build_id == build_id))
    if stored > capture_limit:
        raise ValueError("Persistente Originalstände überschreiten gemeinsam die Auftragsgrenze")


def store_original_resource_batch(build_id, source_sha256, directory, expected):
    if not isinstance(source_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", source_sha256):
        raise ValueError("Originaldateien benötigen ihren eindeutig gebundenen Quellstand")
    if not isinstance(expected, dict) or not 1 <= len(expected) <= 32:
        raise ValueError("Originaldateisicherung benötigt eine begrenzte eindeutige Auftragsmenge")
    root, manifest, digest = open_source_archive(directory)
    recorded = set()
    for entry, content in source_archive_entries(root, manifest):
        value = expected.get(entry["url"])
        if value is None:
            store_original_resource(build_id, source_sha256, entry, content)
            continue
        if entry["url"] in recorded or not isinstance(value, dict):
            raise ValueError("Originaldateisicherung enthält fremde oder doppelte Quelladressen")
        if any(value.get(key) != entry[key] for key in ["final_url", "sha256", "bytes", "content_type"]):
            raise ValueError("Originaldateisicherung widerspricht ihren tatsächlich empfangenen Herkunftsdaten")
        recorded.add(entry["url"])
        store_original_resource(build_id, source_sha256, entry, content)
    if recorded != set(expected):
        raise ValueError("Mindestens eine tatsächlich geladene Originaldatei fehlt im gesicherten Bestand")
    check_original_storage_limit(build_id)
    return {"resources": len(recorded), "bytes": manifest["bytes"], "manifest_sha256": digest}
