import hashlib

from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.original_download_archive import captured_download
from app.source_download_archive import archived_source_download
from app.website_media_budget import require_asset_budget


def prepare_download_asset(progress, workspace, assets, records, plan, url):
    from app.source_downloads import download_asset_ready

    progress.verify()
    asset, record = assets.get(url), records.get(url)
    if not download_asset_ready(asset, record, url):
        result = captured_download(progress, url) or archived_source_download(progress, url)
        if result is None:
            raise MediaUnavailable("Originaldownload fehlt im gesicherten Erfassungsbestand")
        metadata, content = result
        path = "assets/download-" + hashlib.sha256(url.encode()).hexdigest()[:20] + metadata["extension"]
        value = {**metadata, "kind": "FILE", "url": url, "path": path, "bytes": len(content)}
        if record is not None and value != record:
            raise MediaUnavailable("Originaldownload hat sich seit der gespeicherten Übernahme verändert")
        if asset and (asset.path != path or asset.sha256 != metadata["sha256"] or asset.source_sha256 != metadata["source_sha256"]):
            raise MediaUnavailable("Originaldownload weicht von der bereits gespeicherten Datei ab")
        progress.verify(lock=True)
        require_asset_budget(progress.build_id, path, content, asset)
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
    records[url] = record
    return record
