from io import BytesIO

from PIL import Image

from app.media_cache import restore_cached_media
from app.media_process import MediaUnavailable
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import inventory_digest
from app.source_image_collection import cached_source_images
from app.source_image_information import source_information_policy
from app.source_image_urls import source_image_urls
from app.source_image_variants import preferred_source_images, source_image_visibility
from app.source_missing_images import missing_image_urls
from app.source_original_display import original_display_receipts
from app.source_prepared_image import prepared_image_entry


def source_media_identity(review):
    return inventory_digest(
        {key: review.get(key) for key in ("source", "original_image_information", "original_audit", "original_resources", "source_image_recoveries")}
    )


def prepare_source_media(progress, workspace):
    return prepare_original_media(progress, workspace)


def prepare_original_media(progress, workspace):
    missing_image_urls(progress.state)
    if progress.state.get("source_media_library_policy") == 12 and progress.state.get("source_media_identity") == source_media_identity(
        progress.state
    ):
        restore_cached_media(progress, workspace)
        return
    progress.save("SOURCE_MEDIA")
    issues = []
    assets = cached_source_images(progress, issues)
    receipts = original_display_receipts(progress, assets)
    assets, aliases = preferred_source_images(assets, receipts)
    source = planned_original_source(progress.state)
    progress.save(
        "SOURCE_MEDIA_PARTIAL" if issues else "SOURCE_IMAGES_READY",
        source_images_collected=len(assets),
        source_images_total=len(source_image_urls(source, variants=False)),
    )
    visibility = source_image_visibility(source)
    information = progress.state.get("original_image_information", {}).get("images", {})
    original_paths = {entry["path"] for entry in progress.state.get("media_library", [])}
    plan = [entry for entry in progress.state.get("media_plan", []) if entry["path"] not in original_paths]
    library, incoming = [], {}

    def prepare(asset):
        progress.verify()
        content, path = asset.content, asset.path
        width = height = None
        if asset.content_type != "image/svg+xml":
            with Image.open(BytesIO(content)) as image:
                width, height = image.size
        if sum(map(len, incoming.values())) + len(content) > 50 * 1024 * 1024:
            raise MediaUnavailable("Vorbereitete Bilder überschreiten die Website-Grenze")
        receipt = receipts.get(asset.source_url)
        decision = "ORIGINAL_SIZE" if receipt else "NATIVE_SIZE"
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
        workspace.receive_media({path: content})
        incoming[path] = content
        plan.append({"path": path, "url": asset.source_url})
        library.append(entry)

    for asset in assets:
        collect_check("prepare_original_image", asset.path, lambda asset=asset: prepare(asset), issues)
    progress.verify(lock=True)
    progress.save(
        "SOURCE_MEDIA_PARTIAL" if issues else "SOURCE_MEDIA_READY",
        source_media_version=12,
        source_media_library_policy=None if issues else 12,
        source_media_identity=source_media_identity(progress.state),
        source_information_policy=source_information_policy,
        media_plan=plan,
        media_library=library,
        source_image_failure=None,
        **({"source_review": None, "source_review_step": None} if progress.state.get("source_review_step") == "media_quality" else {}),
    )
    unavailable = [issue for issue in issues if issue.get("check") == "original_image"]
    progress.save(progress.state["stage"], media_unavailable=unavailable)
    require_no_findings("source_media", [issue for issue in issues if issue not in unavailable])
