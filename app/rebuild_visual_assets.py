import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.models import WebsiteAsset

visual_asset_fields = {"path", "url", "quality", "sha256", "source_sha256", "bytes", "width", "height"}


def visual_asset_metadata(entry, inventory, source_hashes):
    return {
        **{key: entry[key] for key in ["path", "url", "quality", "sha256", "width", "height"]},
        "bytes": inventory[entry["path"]],
        "source_sha256": source_hashes[entry["path"]],
    }


def own_visual_asset(build_id, entry, qualities):
    if not isinstance(entry, dict) or set(entry) != visual_asset_fields or entry["quality"] not in qualities:
        raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt ihre vollständige Herkunft")
    if not isinstance(entry["path"], str):
        raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt einen eindeutigen Dateipfad")
    row = database.session.scalar(
        select(WebsiteAsset).where(WebsiteAsset.build_id == build_id, WebsiteAsset.path == entry["path"], WebsiteAsset.source_url == entry["url"])
    )
    if row is None or row.content is None or row.source_sha256 != entry["source_sha256"]:
        raise ValueError("Eigene tatsächlich vorbereitete Bildreferenz fehlt im aktuellen Website-Auftrag")
    if type(entry["bytes"]) is not int or not 0 < entry["bytes"] <= 20 * 1024 * 1024 or len(row.content) != entry["bytes"]:
        raise ValueError("Vorbereitete Bildreferenz besitzt eine ungültige tatsächliche Größe")
    if row.sha256 != entry["sha256"] or hashlib.sha256(row.content).hexdigest() != entry["sha256"]:
        raise ValueError("Vorbereitete Bildreferenz wurde seit der Nachbauplanung verändert")
    with Image.open(BytesIO(row.content)) as image:
        dimensions = [entry["width"], entry["height"]]
        if any(type(side) is not int for side in dimensions) or dimensions != list(image.size):
            raise ValueError("Vorbereitete Bildreferenz besitzt widersprüchliche tatsächliche Abmessungen")
        image.verify()
    return row.content
