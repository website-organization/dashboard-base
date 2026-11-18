import hashlib
from io import BytesIO

from PIL import Image
from sqlalchemy import func, select

from app.database import database
from app.media_downloads import parallel_media
from app.media_process import MediaUnavailable, collect_public_media
from app.models import WebsiteAsset
from app.panorama_projection import panorama_original_faces, panorama_projection_policy, project_original_face
from app.source_function_inventory import inventory_digest


def collect_panorama_face(entry):
    url, geometry = entry
    metadata, content = collect_public_media(url)
    return url, project_original_face(metadata, content, geometry)


def panorama_asset_prefix(url, geometry):
    identity = inventory_digest({"url": url, **geometry, "policy": panorama_projection_policy})[:20]
    return "assets/panorama-" + identity


def prepare_panorama_media(progress, workspace):
    faces = panorama_original_faces(progress.state["source"])
    if not faces:
        return
    progress.verify()
    cached = database.session.scalars(select(WebsiteAsset).where(WebsiteAsset.build_id == progress.build_id)).all()
    by_path = {asset.path: asset for asset in cached if asset.path.startswith("assets/panorama-")}
    selected = {}
    for url, geometry in faces.items():
        prefix = panorama_asset_prefix(url, geometry)
        matching = [asset for path, asset in by_path.items() if path.rsplit(".", 1)[0] == prefix]
        if len(matching) > 1:
            raise MediaUnavailable("Panorama-Zwischenspeicher besitzt mehrere widersprüchliche Projektionsdateien")
        selected[url] = matching[0] if matching else None
    pending = [(url, geometry) for url, geometry in faces.items() if selected[url] is None or selected[url].content is None]
    with parallel_media(pending, collect_panorama_face) as downloads:
        for url, (metadata, content) in downloads:
            progress.verify(lock=True)
            asset = selected[url]
            if asset and (asset.sha256 != metadata["sha256"] or asset.source_sha256 != metadata["source_sha256"]):
                raise MediaUnavailable("Original-Panoramabilder wurden seit ihrer geprüften Übernahme verändert")
            total = database.session.scalar(
                select(func.coalesce(func.sum(func.octet_length(WebsiteAsset.content)), 0)).where(WebsiteAsset.build_id == progress.build_id)
            )
            if total + len(content) > 50 * 1024 * 1024:
                raise MediaUnavailable("Panorama- und Website-Medien überschreiten gemeinsam die Website-Grenze")
            if asset is None:
                path = panorama_asset_prefix(url, faces[url]) + metadata["extension"]
                asset = WebsiteAsset(build_id=progress.build_id, path=path, source_url=url)
                database.session.add(asset)
            asset.content_type, asset.content = metadata["content_type"], content
            asset.sha256, asset.source_sha256 = metadata["sha256"], metadata["source_sha256"]
            database.session.commit()
            selected[url] = asset
    plan = {entry["path"]: entry for entry in progress.state.get("media_plan", [])}
    library = {entry["path"]: entry for entry in progress.state.get("media_library", [])}
    incoming = {}
    for url, asset in selected.items():
        if asset.content is None or hashlib.sha256(asset.content).hexdigest() != asset.sha256:
            raise MediaUnavailable("Geprüfte Panorama-Mediendatei fehlt oder wurde verändert")
        with Image.open(BytesIO(asset.content)) as image:
            width, height = image.size
        incoming[asset.path] = asset.content
        plan[asset.path] = {"path": asset.path, "url": url}
        library[asset.path] = {"path": asset.path, "url": url, "width": width, "height": height, "quality": "ORIGINAL_PROJECTION"}
    workspace.receive_media(incoming)
    progress.save(progress.state["stage"], media_plan=list(plan.values()), media_library=list(library.values()))
