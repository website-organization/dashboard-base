import hashlib
from pathlib import Path

from sqlalchemy import func, select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.panorama_projection import panorama_original_faces
from app.website_limits import maximum_website_bytes
from app.website_validation import SiteValidationError


def receive_media_asset(progress, workspace, entry, received, collect):
    progress.verify()
    asset = database.session.scalar(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == entry["path"]))
    if asset is None:
        if received is None:
            raise MediaUnavailable("Vorbereitete Mediendatei besitzt keine gesicherten Eingabedaten")
        metadata, content = received
        suffix = Path(entry["path"]).suffix.lower()
        if suffix != metadata["extension"] and not (suffix == ".jpeg" and metadata["extension"] == ".jpg"):
            raise SiteValidationError(
                {
                    "step": "media",
                    "issues": [{"path": entry["path"], "code": "media-extension-mismatch", "expected_extension": metadata["extension"]}],
                }
            )
        progress.verify(lock=True)
        total = database.session.scalar(
            select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
        )
        if total + len(content) > maximum_website_bytes:
            raise MediaUnavailable("Medien-Zwischenspeicher überschreitet die Website-Grenze")
        asset = WebsiteAsset(
            build_id=progress.build_id,
            path=entry["path"],
            source_url=entry["url"],
            content_type=metadata["content_type"],
            source_sha256=metadata["source_sha256"],
            sha256=metadata["sha256"],
            content=content,
        )
        database.session.add(asset)
        database.session.commit()
    if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
        entry = {"path": asset.path, "url": asset.source_url}
        faces = panorama_original_faces(progress.state["source"])
        if asset.source_url in faces:
            entry["projection"] = faces[asset.source_url]
        metadata, content = collect(entry)
        if metadata["sha256"] != asset.sha256 or metadata["source_sha256"] != asset.source_sha256:
            raise MediaUnavailable("Originalmedien haben sich seit der gespeicherten Übernahme geändert")
        progress.verify(lock=True)
        asset.content = content
        database.session.commit()
    workspace.receive_media({asset.path: asset.content})
