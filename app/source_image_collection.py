import hashlib

from sqlalchemy import select

from app.database import database
from app.media_downloads import media_result, settled_media
from app.media_formats import verified_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rebuild_source_projection import planned_original_source
from app.source_archived_media import archived_image_collector, archived_source_images
from app.source_image_recovery import declared_image_recoveries
from app.source_image_urls import source_image_urls
from app.source_missing_images import save_missing_image, source_image_requests


def cached_source_images(progress, findings=None):
    issues = [] if findings is None else findings
    source = planned_original_source(progress.state)
    urls, required = source_image_urls(source), set(source_image_urls(source, variants=False))
    query = select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path.like("assets/original-%"))
    cached = database.session.scalars(query).all()
    original = {asset.source_url: asset for asset in cached if asset.path.startswith("assets/original-") and "-sharp." not in asset.path}
    total = sum(len(asset.content or b"") for asset in original.values())
    progress.verify()
    recoveries = declared_image_recoveries(source)
    archived = archived_source_images(progress, [*urls, *(entry["url"] for entry in recoveries.values())], tolerant=True)
    for url, value in archived.items():
        if (
            isinstance(value, Exception)
            or url in original
            and (
                value[0].get("source_unavailable")
                or original[url].source_sha256 != value[0]["source_sha256"]
                or original[url].sha256 != value[0]["sha256"]
                or original[url].content is None
                or hashlib.sha256(original[url].content).hexdigest() != original[url].sha256
            )
        ):
            previous = original.pop(url, None)
            if previous is not None:
                total -= len(previous.content or b"")
    pending = source_image_requests(progress.state, urls, required, original, recoveries)

    def receive(url, result):
        nonlocal total
        progress.verify(lock=True)
        if result is None:
            return
        metadata, content = result
        if unavailable := metadata.get("source_unavailable"):
            save_missing_image(progress, url, unavailable)
            return
        if not metadata["content_type"].startswith("image/"):
            return
        if total + len(content) > 50 * 1024 * 1024:
            raise MediaUnavailable("Originalbilder überschreiten die Website-Grenze")
        path = "assets/original-" + hashlib.sha256(url.encode()).hexdigest()[:20] + metadata["extension"]
        asset = database.session.scalar(
            select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == path)
        ) or WebsiteAsset(
            build_id=progress.build_id,
            path=path,
            source_url=url,
            content_type=metadata["content_type"],
            source_sha256=metadata["source_sha256"],
            sha256=metadata["sha256"],
            content=content,
        )
        if asset.source_url != url:
            raise MediaUnavailable("Originalbildpfad gehört zu einer anderen gesicherten Quelladresse")
        asset.content_type, asset.source_sha256 = metadata["content_type"], metadata["source_sha256"]
        asset.sha256, asset.content = metadata["sha256"], content
        database.session.add(asset)
        if recovery := metadata.get("source_recovery"):
            progress.save(progress.state["stage"], source_image_recoveries={**progress.state.get("source_image_recoveries", {}), url: recovery})
        else:
            database.session.commit()
        original[url] = asset
        total += len(content)

    with settled_media(pending, archived_image_collector(progress, urls, archived)) as downloads:
        for request, result, error in downloads:
            if error is not None and not isinstance(error, MediaUnavailable):
                raise error
            value = collect_check("original_image", request[0], lambda result=result, error=error: media_result(result, error), issues)
            if value is not None:
                url, received = value
                collect_check("original_image_cache", url, lambda url=url, received=received: receive(url, received), issues)

    def verify(asset):
        if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Zwischengespeichertes Originalbild fehlt oder wurde verändert")
        verified_media(asset.content_type, asset.content)
        return asset

    assets = []
    for url in urls:
        if url in original:
            asset = collect_check("original_image_integrity", url, lambda url=url: verify(original[url]), issues)
            if asset is not None:
                assets.append(asset)
    if findings is None:
        require_no_findings("original_images", issues)
    return assets
