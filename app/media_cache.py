import hashlib

from sqlalchemy import select
from sqlalchemy.orm import defer

from app.agent_media import media_changes, source_media_plan
from app.database import database
from app.media_asset_preparation import receive_media_asset
from app.media_downloads import media_result, settled_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.panorama_projection import panorama_original_faces, project_original_face
from app.pipeline_check_collection import collect_check, require_no_findings
from app.rebuild_source_projection import planned_original_source
from app.source_archived_media import archived_image_collector, archived_source_images
from app.source_asset_content import asset_content
from app.source_image_recovery import declared_image_recoveries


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
    recoveries = declared_image_recoveries(source)
    urls = {entry["url"] for entry in plan} | {entry["url"] for entry in recoveries.values()}
    archived = archived_source_images(progress, urls, tolerant=True, images_only=False)
    collector = archived_image_collector(progress, urls, archived)

    def collect(entry):
        _, result = collector((entry["url"], False, recoveries.get(entry["url"])))
        if result is None or result[0].get("source_unavailable"):
            raise MediaUnavailable("Geplantes Originalmedium ist laut Erfassungsarchiv nicht verfügbar: " + entry["url"])
        metadata, content = result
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
    query = select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id).options(defer(WebsiteAsset.content))
    for asset in database.session.scalars(query):
        if selected.get(asset.path) != asset.source_url:
            continue
        with asset_content(asset) as content:
            if content is not None and hashlib.sha256(content).hexdigest() == asset.sha256:
                workspace.receive_media({asset.path: content})


def cached_resource_bindings(progress):
    records = database.session.execute(
        select(WebsiteAsset.path, WebsiteAsset.source_url, WebsiteAsset.sha256).where(WebsiteAsset.build_id == progress.build_id)
    )
    return [{"path": path, "url": url, "sha256": digest} for path, url, digest in records]
