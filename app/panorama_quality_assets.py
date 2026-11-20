import hashlib

from sqlalchemy import func, select

from app.database import database
from app.generation_invalidation import invalidate_prepared_generation
from app.image_quality_cache import image_dimensions
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.website_limits import maximum_website_bytes


def apply_panorama_quality(progress, workspace, entry, metadata, content, receipt):
    asset = database.session.scalar(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == entry["path"]))
    if (
        asset is None
        or asset.source_url != entry["url"]
        or asset.source_sha256 != entry["source_sha256"]
        or asset.sha256 != entry["sha256"]
        or asset.content is None
        or hashlib.sha256(asset.content).hexdigest() != asset.sha256
        or (workspace.site / asset.path).is_symlink()
        or (workspace.site / asset.path).read_bytes() != asset.content
    ):
        raise MediaUnavailable("Panorama-Schärfeprüfung darf nur die eigene unveränderte vorbereitete Fläche ersetzen")
    previous_path, previous_hash = asset.path, asset.sha256
    path = previous_path.rsplit(".", 1)[0] + metadata["extension"]
    collision = database.session.scalar(select(WebsiteAsset.id).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == path))
    if path != previous_path and ((workspace.site / path).exists() or collision):
        raise MediaUnavailable("Geprüfte Panorama-Dateiendung widerspricht einer vorhandenen Datei")
    progress.verify(lock=True)
    total = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
    )
    if total - len(asset.content) + len(content) > maximum_website_bytes:
        raise MediaUnavailable("Geprüfte scharfe Panorama-Dateien überschreiten gemeinsam die Website-Grenze")
    workspace.receive_media({path: content})
    if path != previous_path:
        (workspace.site / previous_path).unlink()
    asset.path, asset.content, asset.content_type, asset.sha256 = path, content, metadata["content_type"], metadata["sha256"]
    database.session.commit()
    width, height = image_dimensions(content)
    prepared = {**entry, "path": path, "sha256": asset.sha256, "width": width, "height": height, "panorama_quality": receipt}
    library = [prepared if value["path"] == previous_path else value for value in progress.state["media_library"]]
    plan = [{**value, "path": path} if value["path"] == previous_path else value for value in progress.state["media_plan"]]
    if path != previous_path or asset.sha256 != previous_hash:
        invalidate_prepared_generation(progress)
    progress.save("PANORAMA_QUALITY", media_library=library, media_plan=plan)
