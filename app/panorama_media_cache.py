import hashlib
import re

from sqlalchemy import select

from app.agent_files import website_path
from app.database import database
from app.media_formats import verified_image
from app.media_process import MediaUnavailable
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest


def archived_panorama_inputs(progress, faces):
    source = inventory_digest(progress.state["source"])
    rows = database.session.scalars(
        select(WebsiteSourceResource).where(
            WebsiteSourceResource.build_id == progress.build_id,
            WebsiteSourceResource.source_sha256 == source,
            WebsiteSourceResource.url.in_(faces),
        )
    ).all()
    result = {}
    for row in rows:
        content = row.content
        identity = {"url": row.url, "final_url": row.final_url, "sha256": row.sha256}
        if (
            not content
            or len(content) != row.size
            or hashlib.sha256(content).hexdigest() != row.sha256
            or inventory_digest(identity) != row.resource_key
        ):
            raise MediaUnavailable("Gesicherte originale Panoramafläche fehlt oder wurde verändert")
        try:
            extension, mime, verified = verified_image(content)
        except (OSError, ValueError):
            raise MediaUnavailable("Gesicherte originale Panoramafläche enthält kein gültiges unterstütztes Bild") from None
        if verified != content:
            raise MediaUnavailable("Gesicherte originale Panoramafläche widerspricht ihrem tatsächlichen Bildformat")
        metadata = {"extension": extension, "content_type": mime, "source_sha256": row.sha256, "sha256": row.sha256, "final_url": row.final_url}
        incoming = metadata, content
        if row.url in result and result[row.url] != incoming:
            raise MediaUnavailable("Gesicherte originale Panoramafläche besitzt widersprüchliche Antwortstände")
        result[row.url] = incoming
    known = progress.state.get("original_resources", {}).get("responses", {})
    for url in faces:
        expected = known.get(url, {})
        if expected.get("status") == "CAPTURED" and (url not in result or result[url][0]["source_sha256"] != expected.get("sha256")):
            raise MediaUnavailable("Bereits gesicherte originale Panoramafläche fehlt im eigenen aktuellen Quellarchiv")
    return result


def discard_obsolete_panorama_media(workspace, cached, prefixes, assigned, faces):
    pattern = r"assets/panorama-[a-f0-9]{20}\.(?:png|jpg|jpeg|webp|avif|gif|ico)"
    obsolete = [
        asset
        for asset in cached
        if asset.path.rsplit(".", 1)[0] not in prefixes
        and (asset.path in assigned or asset.source_url in faces and re.fullmatch(pattern, asset.path))
    ]
    if not obsolete:
        return set()
    files = workspace.inventory()
    for asset in obsolete:
        name = website_path(asset.path, media=True)
        if not re.fullmatch(pattern, name):
            raise MediaUnavailable("Veraltete Panoramafläche besitzt keinen eindeutig eigenen erzeugten Medienpfad")
        if name in files and hashlib.sha256((workspace.site / name).read_bytes()).hexdigest() != asset.sha256:
            raise MediaUnavailable("Veraltete eigene Panoramafläche wurde im Workspace verändert und darf nicht still entfernt werden")
    for asset in obsolete:
        (workspace.site / asset.path).unlink(missing_ok=True)
        database.session.delete(asset)
    database.session.commit()
    return {asset.path for asset in obsolete}
