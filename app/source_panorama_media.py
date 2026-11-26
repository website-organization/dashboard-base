import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from app.database import database
from app.media_downloads import parallel_media
from app.media_process import MediaUnavailable, collect_public_media
from app.models import WebsiteAsset, WebsiteBuild
from app.panorama_media_cache import archived_panorama_inputs, discard_obsolete_panorama_media
from app.panorama_projection import panorama_original_faces, panorama_projection_policy, project_original_face
from app.panorama_reference_cache import original_panorama_record, preserve_original_panorama
from app.source_function_inventory import inventory_digest
from app.website_limits import maximum_website_bytes


def collect_panorama_face(entry):
    url, geometry, archived = entry
    metadata, content = archived if archived is not None else collect_public_media(url)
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
    archived = archived_panorama_inputs(progress, faces)
    prefixes = {panorama_asset_prefix(url, geometry) for url, geometry in faces.items()}
    assigned = {entry["path"] for entry in progress.state.get("media_library", []) if entry.get("quality") == "ORIGINAL_PROJECTION"}
    obsolete = discard_obsolete_panorama_media(workspace, cached, prefixes, assigned, faces)
    by_path = {asset.path: asset for asset in cached if asset.path.startswith("assets/panorama-")}
    selected = {}
    for url, geometry in faces.items():
        prefix = panorama_asset_prefix(url, geometry)
        matching = [asset for path, asset in by_path.items() if path.rsplit(".", 1)[0] == prefix]
        if len(matching) > 1:
            raise MediaUnavailable("Panorama-Zwischenspeicher besitzt mehrere widersprüchliche Projektionsdateien")
        selected[url] = matching[0] if matching else None
    pending = [
        (url, geometry, archived.get(url))
        for url, geometry in faces.items()
        if selected[url] is None
        or selected[url].content is None
        or original_panorama_record(customer_id, selected[url].source_sha256, geometry["size"]) is None
    ]
    with parallel_media(pending, collect_panorama_face) as downloads:
        for url, (metadata, content, original) in downloads:
            progress.verify(lock=True)
            asset = selected[url]
            if asset and (asset.sha256 != metadata["sha256"] or asset.source_sha256 != metadata["source_sha256"]):
                raise MediaUnavailable("Original-Panoramabilder wurden seit ihrer geprüften Übernahme verändert")
            preserve_original_panorama(progress, customer_id, metadata, original, faces[url]["size"])
            total = database.session.scalar(
                select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
            )
            previous_bytes = len(asset.content or b"") if asset else 0
            if total - previous_bytes + len(content) > maximum_website_bytes:
                raise MediaUnavailable("Panorama- und Website-Medien überschreiten gemeinsam die Website-Grenze")
            if asset is None:
                path = panorama_asset_prefix(url, faces[url]) + metadata["extension"]
                asset = WebsiteAsset(build_id=progress.build_id, path=path, source_url=url)
                database.session.add(asset)
            asset.content_type, asset.content = metadata["content_type"], content
            asset.sha256, asset.source_sha256 = metadata["sha256"], metadata["source_sha256"]
            database.session.commit()
            selected[url] = asset
    plan = {entry["path"]: entry for entry in progress.state.get("media_plan", []) if entry["path"] not in assigned | obsolete}
    previous_library = {entry["path"]: entry for entry in progress.state.get("media_library", [])}
    library = {path: entry for path, entry in previous_library.items() if path not in assigned | obsolete}
    incoming = {}
    for url, asset in selected.items():
        if asset.source_url != url or url in archived and asset.source_sha256 != archived[url][0]["source_sha256"]:
            raise MediaUnavailable("Vorbereitete Panoramafläche widerspricht ihrer eigenen ursprünglichen Quelladresse oder Antwort")
        if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Geprüfte Panorama-Mediendatei fehlt oder wurde verändert")
        with Image.open(BytesIO(asset.content)) as image:
            width, height = image.size
        incoming[asset.path] = asset.content
        plan[asset.path] = {"path": asset.path, "url": url}
        previous = previous_library.get(asset.path, {})
        known = (previous.get("url"), previous.get("source_sha256"), previous.get("sha256"))
        preserved = previous if known == (asset.source_url, asset.source_sha256, asset.sha256) else {}
        preserved = {key: value for key, value in preserved.items() if key != "panorama_quality"}
        library[asset.path] = {
            **preserved,
            "path": asset.path,
            "url": url,
            "width": width,
            "height": height,
            "quality": "ORIGINAL_PROJECTION",
            "sha256": asset.sha256,
            "source_sha256": asset.source_sha256,
        }
    workspace.receive_media(incoming)
    progress.save(progress.state["stage"], media_plan=list(plan.values()), media_library=list(library.values()))
