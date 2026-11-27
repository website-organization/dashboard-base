from sqlalchemy import select

from app.database import database
from app.media_downloads import media_result, settled_media
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild
from app.panorama_asset_preparation import bind_panorama_asset, save_panorama_asset
from app.panorama_media_cache import archived_panorama_inputs, discard_obsolete_panorama_media
from app.panorama_projection import panorama_original_faces, panorama_projection_policy, project_original_face
from app.panorama_reference_cache import original_panorama_record
from app.pipeline_check_collection import collect_check, require_no_findings
from app.source_function_inventory import inventory_digest


def collect_panorama_face(entry):
    url, geometry, archived = entry
    if archived is None:
        raise MediaUnavailable("Panoramafläche fehlt im Erfassungsarchiv; die nächste Erfassung muss sie sichern: " + url)
    metadata, content = archived
    projected, output = project_original_face(metadata, content, geometry)
    return url, (projected, output, content)


def panorama_asset_prefix(url, geometry):
    identity = inventory_digest({"url": url, **geometry, "policy": panorama_projection_policy})[:20]
    return "assets/panorama-" + identity


def prepare_panorama_media(progress, workspace):
    faces = panorama_original_faces(progress.state["source"])
    if not faces:
        return
    progress.verify()
    customer_id = database.session.get(WebsiteBuild, progress.build_id).customer_id
    cached = database.session.scalars(
        select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id, WebsiteAsset.path.like("assets/panorama-%"))
    ).all()
    issues, archived, blocked = [], {}, set()
    for url, geometry in faces.items():
        count = len(issues)
        value = collect_check("panorama_archive", url, lambda url=url, geometry=geometry: archived_panorama_inputs(progress, {url: geometry}), issues)
        archived.update(value or {})
        if len(issues) != count:
            blocked.add(url)
    prefixes = {panorama_asset_prefix(url, geometry) for url, geometry in faces.items()}
    assigned = {entry["path"] for entry in progress.state.get("media_library", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    obsolete = discard_obsolete_panorama_media(workspace, cached, prefixes, assigned, faces)
    by_path = {asset.path: asset for asset in cached if asset.path.startswith("assets/panorama-")}
    selected = {}
    for url, geometry in faces.items():
        prefix = panorama_asset_prefix(url, geometry)
        matching = [asset for path, asset in by_path.items() if path.rsplit(".", 1)[0] == prefix]

        def select_asset(matching=matching):
            if len(matching) > 1:
                raise MediaUnavailable("Panorama-Zwischenspeicher besitzt mehrere widersprüchliche Projektionsdateien")
            return matching[0] if matching else None

        count = len(issues)
        selected[url] = collect_check("panorama_cache_identity", url, select_asset, issues)
        if len(issues) != count:
            blocked.add(url)
    pending = [
        (url, geometry, archived.get(url))
        for url, geometry in faces.items()
        if url not in blocked
        and (
            selected[url] is None
            or selected[url].content is None
            or original_panorama_record(customer_id, selected[url].source_sha256, geometry["size"]) is None
        )
    ]
    with settled_media(pending, collect_panorama_face) as downloads:
        for request, result, error in downloads:
            url = request[0]
            value = collect_check("panorama_input", url, lambda result=result, error=error: media_result(result, error), issues)
            if value is None:
                continue
            asset = collect_check(
                "panorama_cache",
                url,
                lambda url=url, value=value: save_panorama_asset(
                    progress, customer_id, selected[url], url, value[1], faces[url], panorama_asset_prefix(url, faces[url])
                ),
                issues,
            )
            if asset is not None:
                selected[url] = asset
    plan = {entry["path"]: entry for entry in progress.state.get("media_plan", []) if entry["path"] not in assigned | obsolete}
    previous_library = {entry["path"]: entry for entry in progress.state.get("media_library", [])}
    library = {path: entry for path, entry in previous_library.items() if path not in assigned | obsolete}
    for url, asset in selected.items():
        if url in blocked:
            continue
        value = collect_check(
            "panorama_file", url, lambda url=url, asset=asset: bind_panorama_asset(workspace, asset, url, archived, previous_library), issues
        )
        if value is not None:
            plan[value["path"]] = {"path": value["path"], "url": url}
            library[value["path"]] = value
    progress.save(progress.state["stage"], media_plan=list(plan.values()), media_library=list(library.values()))
    require_no_findings("panorama_media", issues)
