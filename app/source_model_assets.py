from PIL import Image
from sqlalchemy import select
import hashlib

from app.database import database
from app.models import WebsiteSourceResource
from app.source_function_inventory import inventory_digest
from app.source_http import SourceUnavailable, fetch_public
from app.source_model_geometry import glb_geometry, model_asset_addresses
from app.source_resource_storage import check_original_storage_limit, store_original_resource


def inspect_model_content(data):
    try:
        return {"status": "GLB_INSPECTED", **glb_geometry(data)}
    except (KeyError, AttributeError, TypeError, ValueError, IndexError, RecursionError, OSError, Image.DecompressionBombError):
        return {"status": "GEOMETRY_UNCONFIRMED"}


def model_resource_key(url, receipt):
    return inventory_digest({"model_url": url, "evidence": {key: value for key, value in receipt.items() if key != "resource_key"}})


def prepare_model_assets(progress):
    archive = progress.state.get("linked_model_documents", {})
    documents = archive.get("documents", {})
    targets = sorted({url for document in documents.values() for url in model_asset_addresses(document)})
    if not targets:
        return
    identity = inventory_digest({"original_viewers": archive["archive_identity"], "model_assets": 1})
    prior = progress.state.get("linked_model_assets", {})
    receipts = dict(prior.get("resources", {})) if prior.get("archive_identity") == identity else {}
    columns = [WebsiteSourceResource.url, WebsiteSourceResource.sha256, WebsiteSourceResource.size, WebsiteSourceResource.resource_key]
    rows = database.session.execute(
        select(*columns).where(WebsiteSourceResource.build_id == progress.build_id, WebsiteSourceResource.source_sha256 == identity)
    )
    stored = {}
    for address, digest, size, key in rows:
        if address in stored:
            raise ValueError("Mehrdeutiger Modellnachweis im selben Originalarchiv")
        stored[address] = (digest, size, key)
    for url in targets:
        receipt, metadata = receipts.get(url), stored.get(url)
        if receipt and receipt["status"] == "UNAVAILABLE" and metadata is None:
            receipt = None
        if receipt and metadata and receipt.get("resource_key") == model_resource_key(url, receipt):
            if (receipt["sha256"], receipt["bytes"], receipt["resource_key"]) != tuple(metadata):
                raise ValueError("3D-Modelldaten stimmen nicht mit ihrem Archivnachweis überein")
            continue
        if metadata or receipt:
            raise ValueError("Der gespeicherte 3D-Modellnachweis widerspricht dem gesicherten Datenbestand")
        progress.verify()
        try:
            final, kind, data = fetch_public(url, maximum_bytes=80 * 1024 * 1024, timeout=75, allow_gzip=True)
        except SourceUnavailable as error:
            receipts[url] = {"status": "UNAVAILABLE", "reason": str(error)}
        else:
            digest = hashlib.sha256(data).hexdigest()
            receipt = {"sha256": digest, "bytes": len(data), "final_url": final, **inspect_model_content(data)}
            key = model_resource_key(url, receipt)
            entry = {"url": url, "final_url": final, "sha256": digest, "bytes": len(data), "key": key, "content_type": kind}
            progress.verify(lock=True)
            store_original_resource(progress.build_id, identity, entry, data)
            check_original_storage_limit(progress.build_id)
            receipts[url] = {"resource_key": key, **receipt}
            del data
        progress.save("SOURCE_RESOURCES", linked_model_assets={"archive_identity": identity, "resources": dict(receipts)})
