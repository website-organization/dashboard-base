import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.models import WebsiteAsset


def prepared_visual_metadata(media, inventory, source_hashes):
    return [
        {
            "path": entry["path"],
            "url": entry["url"],
            "quality": entry["quality"],
            "sha256": entry["sha256"],
            "source_sha256": source_hashes[entry["path"]],
            "bytes": inventory[entry["path"]],
            "width": entry["width"],
            "height": entry["height"],
        }
        for entry in media
        if entry.get("quality") in {"RESTORE", "REBUILD"}
    ]


def prepared_visual_inputs(build_id, context):
    expected = context.get("prepared_visual_evidence", [])
    if not isinstance(expected, list) or len(expected) > 6:
        raise ValueError("Nachbauplanung benötigt höchstens sechs vollständig zugeordnete vorbereitete Bildreferenzen")
    images, paths = [], set()
    fields = {"path", "url", "quality", "sha256", "source_sha256", "bytes", "width", "height"}
    for entry in expected:
        if not isinstance(entry, dict) or set(entry) != fields or entry["quality"] not in {"RESTORE", "REBUILD"}:
            raise ValueError("Vorbereitete Nachbau-Bildreferenz benötigt ihre vollständige Herkunft")
        if not isinstance(entry["path"], str) or entry["path"] in paths:
            raise ValueError("Vorbereitete Nachbau-Bildreferenzen enthalten doppelte oder ungültige Dateien")
        paths.add(entry["path"])
        row = database.session.scalar(
            select(WebsiteAsset).where(WebsiteAsset.build_id == build_id, WebsiteAsset.path == entry["path"], WebsiteAsset.source_url == entry["url"])
        )
        if row is None or row.content is None or row.source_sha256 != entry["source_sha256"]:
            raise ValueError("Eigene tatsächlich vorbereitete Bildreferenz fehlt im aktuellen Website-Auftrag")
        if type(entry["bytes"]) is not int or not 0 < entry["bytes"] <= 8 * 1024 * 1024 or len(row.content) != entry["bytes"]:
            raise ValueError("Vorbereitete Bildreferenz besitzt eine ungültige tatsächliche Größe")
        if row.sha256 != entry["sha256"] or hashlib.sha256(row.content).hexdigest() != entry["sha256"]:
            raise ValueError("Vorbereitete Bildreferenz wurde seit der Nachbauplanung verändert")
        with Image.open(BytesIO(row.content)) as image:
            dimensions = [entry["width"], entry["height"]]
            if any(type(side) is not int for side in dimensions) or dimensions != list(image.size):
                raise ValueError("Vorbereitete Bildreferenz besitzt widersprüchliche tatsächliche Abmessungen")
            image.verify()
        images.append(row.content)
    return images
