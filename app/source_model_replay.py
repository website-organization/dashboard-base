from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from sqlalchemy import and_, or_, select

from app.database import database
from app.models import WebsiteSourceResource
from app.source_audit_archive import publish_audit_rows
from app.source_audit_requests import original_audit_requests, runtime_resource_types
from app.source_function_inventory import inventory_digest
from app.source_model_geometry import model_asset_addresses
from app.source_resource_preparation import captured_original_resources
from app.source_resource_process import collect_public_resources
from app.source_resource_storage import store_original_resource_batch
from app.source_scripts import script_origin


def model_replay_targets(state):
    archive = state.get("linked_model_documents", {})
    assets = state.get("linked_model_assets", {}).get("resources", {})
    targets = {}
    for address, document in sorted(archive.get("documents", {}).items()):
        urls = model_asset_addresses(document)
        if urls and all(assets.get(url, {}).get("status") == "GLB_INSPECTED" for url in urls):
            targets[address] = {url: assets[url]["sha256"] for url in urls}
    return targets


def model_runtime_identity(progress, address):
    documents = progress.state["linked_model_documents"]["archive_identity"]
    return inventory_digest({"viewer_runtime": 1, "origin": script_origin(address), "documents": documents})


def model_replay_archive(progress, directory, identifier, source, address, models):
    resource = WebsiteSourceResource
    document = progress.state["linked_model_documents"]
    assets = progress.state["linked_model_assets"]
    scopes = or_(
        and_(resource.source_sha256 == document["archive_identity"], resource.url == address),
        and_(resource.source_sha256 == assets["archive_identity"], resource.url.in_(models)),
        resource.source_sha256 == model_runtime_identity(progress, address),
    )
    rows = database.session.scalars(
        select(resource).where(resource.build_id == progress.build_id, scopes).order_by(resource.url).execution_options(yield_per=4)
    )
    confirmed = {}

    def checked_rows():
        for row in rows:
            if row.url in confirmed:
                raise ValueError("Mehrdeutige Laufzeitdatei im Originalviewer-Archiv")
            confirmed[row.url] = row.sha256
            yield row

    result = publish_audit_rows(directory, identifier, source, checked_rows(), models)
    expected = {address: document["documents"][address]["document_sha256"], **models}
    if any(confirmed.get(url) != digest for url, digest in expected.items()):
        raise ValueError("Modell oder Originaldokument fehlt im Browserarchiv")
    return result


def collect_viewer_dependencies(progress, address, views, directory, unavailable, *, runtime_identity=None, media_variants=()):
    requests = [entry for view, _ in views for entry in original_audit_requests(view["requests"])]
    extensions = (".js", ".mjs", ".css", ".wasm", ".json", ".hdr", ".ktx2", ".png", ".jpg", ".webp")
    origin = script_origin(address)
    pending = set()
    for entry in requests:
        url = entry["url"]
        if entry["method"] != "GET" or entry["status"] != "MISSING" or url in unavailable or script_origin(url) != origin:
            continue
        kind = entry["resource_type"]
        extra_media = runtime_identity is not None and kind == "media"
        if kind in runtime_resource_types or extra_media or kind in {"fetch", "xhr"} and urlsplit(url).path.lower().endswith(extensions):
            pending.add(url)
    if media_variants:
        variants = {u for u in media_variants if script_origin(u) == origin and u not in unavailable}
        captured = captured_original_resources(progress.build_id, runtime_identity, sorted(variants))
        pending.update(variants - captured.keys())
    if len(pending) > 256:
        raise ValueError("Die offenen Originalviewer-Abhängigkeiten überschreiten den begrenzten Browserauftrag")
    urls = sorted(pending)
    for start in range(0, len(urls), 24):
        progress.verify()
        with TemporaryDirectory(prefix="model-browser-", dir=directory) as archive:
            entries = collect_public_resources(urls[start : start + 24], archive)
            captured = {entry["url"]: entry for entry in entries if entry["status"] == "CAPTURED"}
            progress.verify(lock=True)
            if captured:
                store_original_resource_batch(progress.build_id, runtime_identity or model_runtime_identity(progress, address), archive, captured)
            unavailable.update({entry["url"]: entry["reason"] for entry in entries if entry["status"] == "UNAVAILABLE"})
    return bool(pending)
