import hashlib

from sqlalchemy import func, select
from sqlalchemy.orm import defer

from app.database import database
from app.media_downloads import parallel_media
from app.media_process import MediaHttpUnavailable, MediaUnavailable, collect_public_media
from app.models import WebsiteAsset
from app.original_download_archive import captured_download
from app.source_document_downloads import prepare_document_downloads
from app.source_download_migrations import recover_source_download, recovered_download_valid
from app.source_download_urls import source_download_urls
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes
from app.website_limits import maximum_website_bytes


def collect_source_download(url):
    try:
        metadata, content = collect_public_media(url, timeout=50, response_filename=True)
    except MediaHttpUnavailable as error:
        metadata, content = recover_source_download(url, error)
    if metadata["source_sha256"] != metadata["sha256"]:
        raise MediaUnavailable("Originaldownload kann nicht unverändert als geprüfte Datei übernommen werden")
    return metadata, content


def download_asset_ready(asset, record, url):
    return (
        asset is not None
        and isinstance(record, dict)
        and record.get("kind") == "FILE"
        and asset.source_url == record.get("url") == url
        and recovered_download_valid(record, url)
        and asset.path == record.get("path")
        and asset.content_type == record.get("content_type")
        and asset.source_sha256 == record.get("source_sha256") == asset.sha256 == record.get("sha256")
        and asset.content is not None
        and len(asset.content) == record.get("bytes")
        and hashlib.sha256(asset.content).hexdigest() == asset.sha256
    )


def save_download_preparation(progress, stage, source_sha256, records, plan):
    progress.save(
        stage,
        source_downloads_policy=2,
        source_downloads_source_sha256=source_sha256,
        source_downloads=records.copy(),
        media_plan=list(plan.values()),
    )


def prepare_source_downloads(progress, workspace):
    requested = source_download_urls(progress.state["source"])
    if not requested:
        return []
    routes = page_routes(progress.state["source"])
    urls = [url for url in requested if url not in routes]
    source_sha256 = inventory_digest(progress.state["source"])
    compatible = progress.state.get("source_downloads_policy") == 2 and progress.state.get("source_downloads_source_sha256") == source_sha256
    records = {entry["url"]: entry for entry in progress.state.get("source_downloads", [])} if compatible else {}
    documents = prepare_document_downloads(progress, requested, routes, records)
    progress.verify()
    query = select(WebsiteAsset).where(
        WebsiteAsset.build_id == progress.build_id, WebsiteAsset.source_url.in_(urls), WebsiteAsset.path.like("assets/download-%")
    )
    cached = database.session.scalars(query.options(defer(WebsiteAsset.content))).all()
    if len({asset.source_url for asset in cached}) != len(cached):
        raise MediaUnavailable("Originaldownloads besitzen widersprüchliche eigene Cachedateien")
    assets = {asset.source_url: asset for asset in cached}
    captured = {}
    pending = []
    for url in urls:
        asset = assets.get(url)
        if not download_asset_ready(asset, records.get(url), url):
            if result := captured_download(progress, url):
                captured[url] = result
            else:
                pending.append(url)
        if asset is not None:
            database.session.expire(asset, ["content"])
    previous_stage = progress.state.get("stage", "PENDING")
    initial = previous_stage in {
        "PENDING",
        "SOURCE_READY",
        "SOURCE_FILES_READY",
        "SOURCE_MEDIA",
        "SOURCE_MEDIA_READY",
        "SOURCE_DOWNLOADS",
        "DOWNLOADS_READY",
    }
    if pending and initial:
        progress.save("SOURCE_DOWNLOADS")
    plan = {entry["path"]: entry for entry in progress.state.get("media_plan", [])}
    selected = []
    with parallel_media(pending, collect_source_download) as downloads:
        for url in urls:
            progress.verify()
            asset, record = assets.get(url), records.get(url)
            if not download_asset_ready(asset, record, url):
                metadata, content = captured[url] if url in captured else next(downloads)
                path = "assets/download-" + hashlib.sha256(url.encode()).hexdigest()[:20] + metadata["extension"]
                value = {**metadata, "kind": "FILE", "url": url, "path": path, "bytes": len(content)}
                if record is not None and value != record:
                    raise MediaUnavailable("Originaldownload hat sich seit der gespeicherten Übernahme verändert")
                if asset and (asset.path != path or asset.sha256 != metadata["sha256"] or asset.source_sha256 != metadata["source_sha256"]):
                    raise MediaUnavailable("Originaldownload weicht von der bereits gespeicherten Datei ab")
                progress.verify(lock=True)
                total = database.session.scalar(
                    select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
                )
                retained_bytes = len(asset.content or b"") if asset else 0
                if total - retained_bytes + len(content) > maximum_website_bytes:
                    raise MediaUnavailable("Originaldownloads und Website-Medien überschreiten gemeinsam die Website-Grenze")
                if asset is None:
                    asset = WebsiteAsset(build_id=progress.build_id, path=path, source_url=url)
                    database.session.add(asset)
                asset.content_type, asset.content = metadata["content_type"], content
                asset.sha256, asset.source_sha256 = metadata["sha256"], metadata["source_sha256"]
                database.session.commit()
                record = value
            workspace.receive_media({asset.path: asset.content})
            database.session.expire(asset, ["content"])
            plan[asset.path] = {"path": asset.path, "url": url}
            selected.append(record)
            records[url] = record
            if url in pending:
                checkpoint = [records[address] for address in urls if address in records]
                save_download_preparation(progress, "SOURCE_DOWNLOADS" if initial else previous_stage, source_sha256, checkpoint + documents, plan)
    selected.extend(documents)
    final_stage = "DOWNLOADS_READY" if initial else previous_stage
    changed = selected != progress.state.get("source_downloads") or list(plan.values()) != progress.state.get("media_plan")
    if pending or not compatible or changed or progress.state.get("stage") != final_stage:
        save_download_preparation(progress, final_stage, source_sha256, selected, plan)
    return selected
