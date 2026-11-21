import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import select

from app.database import database
from app.image_evidence_cache import validate_cached_image_evidence
from app.image_quality_cache import assess_images, image_quality_policy
from app.media_cache import restore_cached_media
from app.media_downloads import parallel_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.source_cms_variants import recovered_quality_urls
from app.source_image_information import informative_original_urls, source_image_information, source_information_policy, source_information_ready
from app.source_image_named_variants import named_variants_ready, prepare_named_image_variants
from app.source_image_recovery import collect_source_image, declared_image_recoveries
from app.source_image_urls import source_image_urls
from app.source_image_variants import preferred_source_images, source_image_visibility
from app.source_missing_images import missing_image_urls, save_missing_image, source_image_requests
from app.source_original_display import bounded_original_digests, original_display_receipts
from app.source_prepared_image import prepared_image_entry, prepared_image_selection, save_prepared_image
from app.source_quality_recovery import prepare_with_quality_recovery


def cached_source_images(progress):
    urls, required = source_image_urls(progress.state["source"]), set(source_image_urls(progress.state["source"], variants=False))
    urls = list(dict.fromkeys([*urls, *recovered_quality_urls(progress.state)]))
    query = select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path.like("assets/original-%"))
    cached = database.session.scalars(query).all()
    original = {asset.source_url: asset for asset in cached if asset.path.startswith("assets/original-") and "-sharp." not in asset.path}
    total = sum(len(asset.content or b"") for asset in original.values())
    progress.verify()
    recoveries = declared_image_recoveries(progress.state["source"])
    pending = source_image_requests(progress.state, urls, required, original, recoveries)
    with parallel_media(pending, collect_source_image) as downloads:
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
            database.session.commit()
            if recovery := metadata.get("source_recovery"):
                progress.save(progress.state["stage"], source_image_recoveries={**progress.state.get("source_image_recoveries", {}), url: recovery})
            original[url] = asset
    assets = [original[url] for url in urls if url in original]
    if any(asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256 for asset in assets):
        raise MediaUnavailable("Zwischengespeichertes Originalbild fehlt oder wurde verändert")
    return assets


def prepare_source_media(progress, workspace):
    return prepare_with_quality_recovery(progress, lambda: prepare_original_media(progress, workspace))


def prepare_original_media(progress, workspace):
    missing_image_urls(progress.state)
    media_ready = (progress.state.get("source_media_version"), progress.state.get("source_media_library_policy")) == (image_quality_policy, 9)
    if media_ready and named_variants_ready(progress.state) and source_information_ready(progress.state):
        validate_cached_image_evidence(progress, image_quality_policy)
        restore_cached_media(progress, workspace)
        return
    progress.save("SOURCE_MEDIA")
    assets = cached_source_images(progress)
    receipts = original_display_receipts(progress, assets)
    assets, aliases = preferred_source_images(assets, receipts)
    progress.save("SOURCE_IMAGES_READY", source_images_collected=len(assets), source_images_total=len(assets))
    assets, aliases = prepare_named_image_variants(progress, assets, aliases, source_image_urls(progress.state["source"], variants=False), receipts)
    visibility = source_image_visibility(progress.state["source"])
    informative = informative_original_urls(progress.state["source"])
    images = []
    for asset in assets:
        content = asset.content
        if asset.content_type not in {"image/png", "image/jpeg", "image/webp", "image/avif"}:
            continue
        with Image.open(BytesIO(content)) as image:
            if getattr(image, "n_frames", 1) == 1:
                images.append({"source_url": asset.source_url, "source_sha256": asset.source_sha256, "content": content, "size": image.size})
    progress.save("SOURCE_IMAGE_INFO")
    information = source_image_information(progress, assets, informative, aliases)
    progress.save("IMAGE_INFO_READY")
    images = [entry for entry in images if information.get(entry["source_url"], {}).get("kind") != "TEXT_GRAPHIC"]
    for entry in images:
        entry["mandatory_quality"] = information.get(entry["source_url"], {}).get("kind") == "VISUAL_CONTENT"
    progress.save("SOURCE_MEDIA_QUALITY")
    receipts = {asset.source_url: receipts[asset.source_url] for asset in assets if asset.source_url in receipts}
    assessments = assess_images(progress, images, bounded_original_digests(images, receipts))
    readings = {entry["source_sha256"]: entry["source_information"] for entry in images if "source_information" in entry}
    information.update({asset.source_url: readings[asset.source_sha256] for asset in assets if asset.source_sha256 in readings})
    plan, library, incoming = [], [], {}
    for asset in assets:
        progress.verify()
        content, path = asset.content, asset.path
        record = assessments.get(asset.source_sha256)
        width = height = retained = None
        decision = "ORIGINAL"
        if asset.content_type != "image/svg+xml":
            extension, content, (width, height), decision, retained = prepared_image_selection(asset, record, receipts)
            if extension:
                path = asset.path.rsplit(".", 1)[0] + "-sharp.png"
                save_prepared_image(progress, asset, path, content)
        incoming[path] = content
        plan.append({"path": path, "url": asset.source_url})
        library.append(prepared_image_entry(asset, path, content, (width, height), decision, aliases, retained))
        related = [url for url in [asset.source_url, *aliases.get(asset.source_url, [])] if url in visibility]
        if facts := information.get(asset.source_url):
            library[-1].update(source_content=True, source_information=facts)
            if facts["kind"] == "TEXT_GRAPHIC":
                library[-1]["quality"] = "TEXT_GRAPHIC"
        if record and record.assessment["decision"] == "REBUILD":
            facts = {"source_sha256": asset.source_sha256, **record.assessment["reconstruction"]["original_information"]}
            library[-1].update(source_content=True, source_information=facts)
        if related and all(visibility[url] for url in related):
            library[-1]["initially_hidden"] = True
        if recovery := progress.state.get("source_image_recoveries", {}).get(asset.source_url):
            library[-1]["source_recovery"] = recovery
    if sum(map(len, incoming.values())) > 50 * 1024 * 1024:
        raise MediaUnavailable("Vorbereitete Bilder überschreiten die Website-Grenze")
    progress.verify(lock=True)
    workspace.receive_media(incoming)
    progress.save(
        "SOURCE_MEDIA_READY",
        source_media_version=image_quality_policy,
        source_media_library_policy=9,
        source_image_variant_policy=1,
        source_information_policy=source_information_policy,
        media_plan=plan,
        media_library=library,
        source_image_failure=None,
        **({"source_review": None, "source_review_step": None} if progress.state.get("source_review_step") == "media_quality" else {}),
    )
