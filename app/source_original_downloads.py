import hashlib
from urllib.parse import urlsplit

from sqlalchemy import select

from app.build_artifact_records import artifact_records
from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.original_download_archive import captured_download
from app.pipeline_check_collection import collect_check, require_no_findings
from app.source_capture_policy import collects_function_intent
from app.source_download_archive import archived_source_download
from app.source_download_urls import source_download_urls
from app.source_function_inventory import inventory_digest
from app.source_resource_storage import check_original_storage_limit, store_original_resource
from app.source_routes import page_routes


def prepare_original_downloads(progress):
    from app.source_downloads import collect_source_download, download_asset_ready

    source = progress.state["source"]
    digest, routes = inventory_digest(source), page_routes(source)
    requested = [url for url in source_download_urls(source) if url not in routes]
    prior = progress.state.get("original_download_information", {})
    saved = dict(prior.get("downloads", {})) if prior.get("source_sha256") == digest and prior.get("policy") == 1 else {}
    unavailable = dict(prior.get("unavailable", {})) if prior.get("source_sha256") == digest and prior.get("policy") == 1 else {}
    compatible = progress.state.get("source_downloads_policy") == 2 and progress.state.get("source_downloads_source_sha256") == digest
    records = {entry["url"]: entry for entry in progress.state.get("source_downloads", [])} if compatible else {}

    def prepare(url):
        if url in unavailable or url in saved and captured_download(progress, url) is not None:
            return
        progress.verify()
        record = records.get(url)
        assets = database.session.scalars(
            select(WebsiteAsset).where(
                WebsiteAsset.build_id == progress.build_id,
                WebsiteAsset.source_url == url,
                WebsiteAsset.path.like("assets/download-%"),
            )
        ).all()
        if len(assets) > 1:
            raise MediaUnavailable("Originaldownload besitzt widersprüchliche eigene Cachedateien")
        asset = assets[0] if assets else None
        if download_asset_ready(asset, record, url):
            metadata = {key: value for key, value in record.items() if key not in {"url", "path", "kind", "bytes"}}
            content = asset.content
        else:
            try:
                metadata, content = archived_source_download(progress, url) or collect_source_download(url)
            except (MediaUnavailable, ValueError) as error:
                original_pdf = urlsplit(url).path.lower().endswith(".pdf")
                unreadable = isinstance(error, MediaUnavailable) or str(error).startswith("Original-PDF ")
                if not collects_function_intent(progress.state) or not original_pdf or not unreadable:
                    raise
                unavailable[url] = {"url": url, "status": "UNAVAILABLE", "reason": str(error)[:4000]}
                progress.save(
                    "ORIG_DOWNLOAD_READY",
                    original_download_information={"policy": 1, "source_sha256": digest, "downloads": saved, "unavailable": unavailable},
                )
                return
        sha256 = hashlib.sha256(content).hexdigest()
        if sha256 != metadata["sha256"] or sha256 != metadata["source_sha256"]:
            raise ValueError("Originaldownload besitzt keine unveränderten gesicherten Bytes")
        entry = {"url": url, "final_url": metadata["final_url"], "sha256": sha256}
        entry.update(key=inventory_digest(entry), bytes=len(content), content_type=metadata["content_type"])
        existing = next(iter(artifact_records("resources", progress.build_id, source_sha256=digest, resource_key=entry["key"])), None)
        if existing is not None:
            entry["content_type"] = existing.content_type
        store_original_resource(progress.build_id, digest, entry, content)
        check_original_storage_limit(progress.build_id)
        saved[url] = {"metadata": metadata, "resource_key": entry["key"], "archive_content_type": entry["content_type"]}
        progress.save(
            "ORIG_DOWNLOAD_READY",
            original_download_information={"policy": 1, "source_sha256": digest, "downloads": saved, "unavailable": unavailable},
        )

    issues = []
    for url in requested:
        collect_check("original_download", url, lambda url=url: prepare(url), issues)
    require_no_findings("original_downloads", issues)
    progress.save(
        "ORIG_DOWNLOADS_DONE",
        original_download_information={"policy": 1, "source_sha256": digest, "downloads": saved, "unavailable": unavailable},
    )
    return saved
