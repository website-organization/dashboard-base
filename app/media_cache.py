from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.orm import defer
import hashlib

from app.agent_media import media_changes, source_media_plan
from app.database import database
from app.media_downloads import parallel_media
from app.media_process import MediaHttpUnavailable, MediaUnavailable, collect_public_media
from app.models import WebsiteAsset
from app.panorama_projection import panorama_original_faces, project_original_face
from app.source_archived_media import archived_source_images
from app.website_limits import maximum_website_bytes
from app.website_validation import SiteValidationError


def collect_original_media(entry):
    try:
        metadata, content = collect_public_media(entry["url"])
        return project_original_face(metadata, content, entry["projection"]) if "projection" in entry else (metadata, content)
    except MediaHttpUnavailable as error:
        if error.status not in {404, 410}:
            raise
        issue = {"path": entry["path"], "code": "original-media-unavailable", "http_status": error.status}
        raise SiteValidationError({"step": "media", "issues": [issue]}) from None


def media_assets(progress, workspace):
    response = progress.state["response"]
    source = {**progress.state["source"], "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
    plan = source_media_plan(progress.state.get("media_plan", []), source, response)
    selected = {entry["path"]: entry["url"] for entry in plan}
    progress.verify(lock=True)
    query = select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id)
    cached = database.session.scalars(query.options(defer(WebsiteAsset.content))).all()
    retained = {asset.path for asset in cached if selected.get(asset.path) == asset.source_url}
    for asset in cached:
        media_changes([{"path": asset.path, "url": asset.source_url}])
        if selected.get(asset.path) != asset.source_url:
            if asset.path not in progress.state["base_names"]:
                (workspace.site / asset.path).unlink(missing_ok=True)
            database.session.delete(asset)
    database.session.commit()
    incoming = {}
    faces = panorama_original_faces(progress.state["source"])
    pending = [entry for entry in plan if entry["path"] not in retained]
    pending = [{**entry, "projection": faces[entry["url"]]} if entry["url"] in faces else entry for entry in pending]
    archived = archived_source_images(progress, {entry["url"] for entry in pending})

    def collect(entry):
        if entry["url"] not in archived:
            return collect_original_media(entry)
        metadata, content = archived[entry["url"]]
        return project_original_face(metadata, content, entry["projection"]) if "projection" in entry else (metadata, content)

    with parallel_media(pending, collect) as downloads:
        return receive_media(progress, workspace, plan, incoming, downloads)


def receive_media(progress, workspace, plan, incoming, downloads):
    for entry in plan:
        progress.verify()
        asset = database.session.scalar(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path == entry["path"]))
        if asset is None:
            metadata, content = next(downloads)
            suffix = Path(entry["path"]).suffix.lower()
            if suffix != metadata["extension"] and not (suffix == ".jpeg" and metadata["extension"] == ".jpg"):
                raise SiteValidationError(
                    {
                        "step": "media",
                        "issues": [{"path": entry["path"], "code": "media-extension-mismatch", "expected_extension": metadata["extension"]}],
                    }
                )
            progress.verify(lock=True)
            total = database.session.scalar(
                select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
            )
            if total + len(content) > maximum_website_bytes:
                raise MediaUnavailable("Medien-Zwischenspeicher überschreitet die Website-Grenze")
            asset = WebsiteAsset(
                build_id=progress.build_id,
                path=entry["path"],
                source_url=entry["url"],
                content_type=metadata["content_type"],
                source_sha256=metadata["source_sha256"],
                sha256=metadata["sha256"],
                content=content,
            )
            database.session.add(asset)
            database.session.commit()
        if asset.content is None:
            raise MediaUnavailable("Gespeicherte Mediendatei fehlt oder wurde verändert")
        if hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            entry = {"path": asset.path, "url": asset.source_url}
            faces = panorama_original_faces(progress.state["source"])
            if asset.source_url in faces:
                entry["projection"] = faces[asset.source_url]
            metadata, content = collect_original_media(entry)
            if metadata["sha256"] != asset.sha256 or metadata["source_sha256"] != asset.source_sha256:
                raise MediaUnavailable("Originalmedien haben sich seit der gespeicherten Übernahme geändert")
            progress.verify(lock=True)
            asset.content = content
            database.session.commit()
        incoming[asset.path] = asset.content
    workspace.receive_media(incoming)
    if plan:
        progress.save("MEDIA_READY", media_plan=plan)
    return {"media": "PASSED", "media_files": len(plan)}


def restore_cached_media(progress, workspace):
    response = progress.state.get("response", {"files": [], "delete": []})
    source = {**progress.state["source"], "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
    plan = source_media_plan(progress.state.get("media_plan", []), source, response)
    selected = {entry["path"]: entry["url"] for entry in plan}
    progress.verify()
    cached = database.session.scalars(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id)).all()
    incoming = {
        asset.path: asset.content
        for asset in cached
        if selected.get(asset.path) == asset.source_url and asset.content is not None and hashlib.sha256(asset.content).hexdigest() == asset.sha256
    }
    workspace.receive_media(incoming)


def cached_resource_bindings(progress):
    records = database.session.execute(
        select(WebsiteAsset.path, WebsiteAsset.source_url, WebsiteAsset.sha256).where(WebsiteAsset.build_id == progress.build_id)
    )
    return [{"path": path, "url": url, "sha256": digest} for path, url, digest in records]
