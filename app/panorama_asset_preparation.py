import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.panorama_reference_cache import preserve_original_panorama
from app.website_limits import maximum_website_bytes


def save_panorama_asset(progress, customer_id, asset, url, result, geometry, prefix):
    metadata, content, original = result
    progress.verify(lock=True)
    if asset and (asset.sha256 != metadata["sha256"] or asset.source_sha256 != metadata["source_sha256"]):
        raise MediaUnavailable("Original-Panoramabilder wurden seit ihrer geprüften Übernahme verändert")
    preserve_original_panorama(progress, customer_id, metadata, original, geometry["size"])
    total = database.session.scalar(
        select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
    )
    previous_bytes = len(asset.content or b"") if asset else 0
    if total - previous_bytes + len(content) > maximum_website_bytes:
        raise MediaUnavailable("Panorama- und Website-Medien überschreiten gemeinsam die Website-Grenze")
    if asset is None:
        asset = WebsiteAsset(build_id=progress.build_id, path=prefix + metadata["extension"], source_url=url)
        database.session.add(asset)
    asset.content_type, asset.content = metadata["content_type"], content
    asset.sha256, asset.source_sha256 = metadata["sha256"], metadata["source_sha256"]
    database.session.commit()
    return asset


def bind_panorama_asset(workspace, asset, url, archived, previous_library):
    if asset is None or asset.source_url != url:
        raise MediaUnavailable("Vorbereitete Panoramafläche fehlt oder gehört zu einer anderen Quelladresse")
    if url in archived and asset.source_sha256 != archived[url][0]["source_sha256"]:
        raise MediaUnavailable("Vorbereitete Panoramafläche widerspricht ihrer eigenen ursprünglichen Antwort")
    if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
        raise MediaUnavailable("Geprüfte Panorama-Mediendatei fehlt oder wurde verändert")
    with Image.open(BytesIO(asset.content)) as image:
        width, height = image.size
    workspace.receive_media({asset.path: asset.content})
    previous = previous_library.get(asset.path, {})
    known = (previous.get("url"), previous.get("source_sha256"), previous.get("sha256"))
    preserved = previous if known == (asset.source_url, asset.source_sha256, asset.sha256) else {}
    return {
        **{key: value for key, value in preserved.items() if key != "panorama_quality"},
        "path": asset.path,
        "url": url,
        "width": width,
        "height": height,
        "quality": "ORIGINAL_PROJECTION",
        "sha256": asset.sha256,
        "source_sha256": asset.source_sha256,
    }
