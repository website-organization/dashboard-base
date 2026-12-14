import hashlib

from sqlalchemy import select

from app.database import database
from app.media_process import MediaHttpUnavailable, MediaUnavailable, collect_public_media
from app.models import WebsiteAsset
from app.original_download_archive import unavailable_original_downloads
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rebuild_source_projection import planned_original_source
from app.source_document_downloads import prepare_document_downloads
from app.source_download_asset import prepare_download_asset
from app.source_download_migrations import recover_source_download, recovered_download_valid
from app.source_download_urls import source_download_urls
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes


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
    source = planned_original_source(progress.state) if progress.state.get("independent_website") else progress.state["source"]
    requested = source_download_urls(source)
    if not requested:
        return []
    routes = page_routes(planned_original_source(progress.state))
    unavailable = unavailable_original_downloads(progress.state)
    urls = [url for url in requested if url not in routes and url not in unavailable]
    source_sha256 = inventory_digest(source)
    compatible = progress.state.get("source_downloads_policy") == 2 and progress.state.get("source_downloads_source_sha256") == source_sha256
    records = {entry["url"]: entry for entry in progress.state.get("source_downloads", [])} if compatible else {}
    issues = []
    documents = prepare_document_downloads(progress, requested, routes, records, issues)
    progress.verify()
    query = select(WebsiteAsset).where(
        WebsiteAsset.build_id == progress.build_id, WebsiteAsset.source_url.in_(urls), WebsiteAsset.path.like("assets/download-%")
    )
    cached = database.session.scalars(query).all()
    if len({asset.source_url for asset in cached}) != len(cached):
        raise MediaUnavailable("Originaldownloads besitzen widersprüchliche eigene Cachedateien")
    assets = {asset.source_url: asset for asset in cached}
    previous_stage = progress.state.get("stage", "PENDING")
    progress.save("SOURCE_DOWNLOADS")
    plan = {entry["path"]: entry for entry in progress.state.get("media_plan", [])}
    selected = []
    for url in urls:
        record = collect_check(
            "source_download", url, lambda url=url: prepare_download_asset(progress, workspace, assets, records, plan, url), issues
        )
        if record is not None:
            selected.append(record)
            save_download_preparation(progress, "SOURCE_DOWNLOADS", source_sha256, selected + documents, plan)
    selected.extend(documents)
    save_download_preparation(progress, previous_stage, source_sha256, selected, plan)
    require_no_findings("source_downloads", issues)
    return selected
