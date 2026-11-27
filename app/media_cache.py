import hashlib

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.agent_media import media_changes, source_media_plan
from app.database import database
from app.media_asset_preparation import receive_media_asset
from app.media_downloads import media_result, settled_media
from app.media_process import MediaHttpUnavailable, collect_public_media
from app.models import WebsiteAsset
from app.panorama_projection import panorama_original_faces, project_original_face
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rebuild_source_projection import planned_original_source
from app.source_archived_media import archived_source_images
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
    source = {**planned_original_source(progress.state), "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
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
    faces = panorama_original_faces(progress.state["source"])
    pending = [entry for entry in plan if entry["path"] not in retained]
    pending = [{**entry, "projection": faces[entry["url"]]} if entry["url"] in faces else entry for entry in pending]
    archived = archived_source_images(progress, {entry["url"] for entry in plan}, tolerant=True)

    def collect(entry):
        if entry["url"] not in archived:
            return collect_original_media(entry)
        if isinstance(archived[entry["url"]], Exception):
            raise archived[entry["url"]]
        metadata, content = archived[entry["url"]]
        return project_original_face(metadata, content, entry["projection"]) if "projection" in entry else (metadata, content)

    pending_by_path = {entry["path"]: entry for entry in pending}

    def collect_entry(entry):
        return collect(pending_by_path.get(entry["path"], entry))

    return receive_media(progress, workspace, plan, retained, collect_entry)


def receive_media(progress, workspace, plan, cached, collect):
    pending = [entry for entry in plan if entry["path"] not in cached]
    issues = []
    with settled_media(pending, collect) as downloads:
        for entry, result, error in downloads:

            def receive(entry=entry, result=result, error=error):
                value = media_result(result, error)
                return receive_media_asset(progress, workspace, entry, value, collect)

            collect_check("media_file", entry["path"], receive, issues)
    for entry in plan:
        if entry["path"] in cached:
            collect_check(
                "cached_media_file", entry["path"], lambda entry=entry: receive_media_asset(progress, workspace, entry, None, collect), issues
            )
    if plan:
        progress.save("MEDIA_PARTIAL" if issues else "MEDIA_READY", media_plan=plan)
    require_no_findings("media", issues)
    return {"media": "PASSED", "media_files": len(plan)}


def restore_cached_media(progress, workspace):
    response = progress.state.get("response", {"files": [], "delete": []})
    source = {**planned_original_source(progress.state), "request_urls": progress.state.get("update_source", {}).get("request_urls", [])}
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
