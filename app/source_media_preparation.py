import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.media_cache import restore_cached_media
from app.media_downloads import parallel_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.rebuild_source_projection import planned_original_source
from app.source_archived_media import archived_image_collector
from app.source_function_inventory import inventory_digest
from app.source_image_information import source_information_policy
from app.source_image_recovery import declared_image_recoveries
from app.source_image_urls import source_image_urls
from app.source_image_variants import preferred_source_images, source_image_visibility
from app.source_missing_images import missing_image_urls, save_missing_image, source_image_requests
from app.source_original_display import original_display_receipts
from app.source_prepared_image import prepared_image_entry


def cached_source_images(progress):
    source = planned_original_source(progress.state)
    urls, required = source_image_urls(source), set(source_image_urls(source, variants=False))
    query = select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path.like("assets/original-%"))
    cached = database.session.scalars(query).all()
    original = {asset.source_url: asset for asset in cached if asset.path.startswith("assets/original-") and "-sharp." not in asset.path}
    total = sum(len(asset.content or b"") for asset in original.values())
    progress.verify()
    recoveries = declared_image_recoveries(source)
    pending = source_image_requests(progress.state, urls, required, original, recoveries)
    with parallel_media(pending, archived_image_collector(progress, urls)) as downloads:
        for url, result in downloads:
            progress.verify(lock=True)
            if result is None:
                continue
            metadata, content = result
            if unavailable := metadata.get("source_unavailable"):
                save_missing_image(progress, url, unavailable)
                continue
            if not metadata["content_type"].startswith("image/"):
                continue
            total += len(content)
            if total > 50 * 1024 * 1024:
                raise MediaUnavailable("Originalbilder überschreiten die Website-Grenze")
            path = "assets/original-" + hashlib.sha256(url.encode()).hexdigest()[:20] + metadata["extension"]
            asset = WebsiteAsset(
                build_id=progress.build_id,
                path=path,
                source_url=url,
                content_type=metadata["content_type"],
                source_sha256=metadata["source_sha256"],
                sha256=metadata["sha256"],
                content=content,
            )
            database.session.add(asset)
            if recovery := metadata.get("source_recovery"):
                progress.save(progress.state["stage"], source_image_recoveries={**progress.state.get("source_image_recoveries", {}), url: recovery})
            else:
                database.session.commit()
            original[url] = asset
    assets = [original[url] for url in urls if url in original]
    if any(asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256 for asset in assets):
        raise MediaUnavailable("Zwischengespeichertes Originalbild fehlt oder wurde verändert")
    return assets


def prepare_source_media(progress, workspace):
    return prepare_original_media(progress, workspace)


def prepare_original_media(progress, workspace):
    missing_image_urls(progress.state)
    identity = inventory_digest(
        {
            key: progress.state.get(key)
            for key in ("source", "original_image_information", "original_audit", "original_resources", "source_image_recoveries")
        }
    )
    if progress.state.get("source_media_library_policy") == 10 and progress.state.get("source_media_identity") == identity:
        restore_cached_media(progress, workspace)
        return
    progress.save("SOURCE_MEDIA")
    assets = cached_source_images(progress)
    receipts = original_display_receipts(progress, assets)
    assets, aliases = preferred_source_images(assets, receipts)
    progress.save("SOURCE_IMAGES_READY", source_images_collected=len(assets), source_images_total=len(assets))
    visibility = source_image_visibility(planned_original_source(progress.state))
    information = progress.state.get("original_image_information", {}).get("images", {})
    original_paths = {entry["path"] for entry in progress.state.get("media_library", [])}
    plan = [entry for entry in progress.state.get("media_plan", []) if entry["path"] not in original_paths]
    library, incoming = [], {}
    for asset in assets:
        progress.verify()
        content, path = asset.content, asset.path
        width = height = None
        if asset.content_type != "image/svg+xml":
            with Image.open(BytesIO(content)) as image:
                width, height = image.size
        receipt = receipts.get(asset.source_url)
        decision = "ORIGINAL_SIZE" if receipt else "NATIVE_SIZE"
        incoming[path] = content
        plan.append({"path": path, "url": asset.source_url})
        entry = prepared_image_entry(asset, path, content, (width, height), decision, aliases, receipt)
        entry["source_sha256"] = asset.source_sha256
        related = [url for url in [asset.source_url, *aliases.get(asset.source_url, [])] if url in visibility]
        facts = information.get(asset.source_url)
        if facts and facts.get("source_sha256") == asset.source_sha256:
            entry.update(source_content=True, source_information=facts)
        if related and all(visibility[url] for url in related):
            entry["initially_hidden"] = True
        if recovery := progress.state.get("source_image_recoveries", {}).get(asset.source_url):
            entry["source_recovery"] = recovery
        library.append(entry)
    if sum(map(len, incoming.values())) > 50 * 1024 * 1024:
        raise MediaUnavailable("Vorbereitete Bilder überschreiten die Website-Grenze")
    progress.verify(lock=True)
    workspace.receive_media(incoming)
    progress.save(
        "SOURCE_MEDIA_READY",
        source_media_version=10,
        source_media_library_policy=10,
        source_media_identity=inventory_digest(
            {
                key: progress.state.get(key)
                for key in ("source", "original_image_information", "original_audit", "original_resources", "source_image_recoveries")
            }
        ),
        source_information_policy=source_information_policy,
        media_plan=plan,
        media_library=library,
        source_image_failure=None,
        **({"source_review": None, "source_review_step": None} if progress.state.get("source_review_step") == "media_quality" else {}),
    )
