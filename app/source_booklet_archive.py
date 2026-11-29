import hashlib
from email.message import Message
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag, urlsplit

from app.build_artifact_records import artifact_records
from app.source_booklet_contents import booklet_contents
from app.source_booklet_documents import booklet_document, linked_booklets
from app.source_booklet_media import verify_booklet_media
from app.source_browser_round import original_resource_round
from app.source_capture_archive import capture_count_limit
from app.source_function_inventory import inventory_digest
from app.source_resource_preparation import captured_original_resources
from app.source_resource_process import collect_public_resources
from app.source_resource_storage import store_original_resource_batch
from app.source_scripts import script_text


def booklet_bytes(progress, identity, receipt):
    content = (
        next(
            iter(
                [
                    row
                    for row in artifact_records("resources", progress.build_id)
                    if (row.build_id == progress.build_id)
                    and (row.source_sha256 == identity)
                    and (row.url == receipt["url"])
                    and (row.sha256 == receipt["sha256"])
                ]
            ),
            None,
        )
    ).content
    if len(content) != receipt["bytes"] or hashlib.sha256(content).hexdigest() != receipt["sha256"]:
        raise ValueError("Gesicherte Broschürendatei stimmt nicht mit ihren Originalbytes überein")
    return content


def collect_booklet_resources(progress, directory, state, urls):
    identity, receipts = state["archive_identity"], state["resources"]
    requested = sorted(set(urls))
    if len(set(receipts) | set(requested)) > capture_count_limit:
        raise ValueError("Die verlinkten Broschüren überschreiten die Anzahl sicherbarer Originaldateien")
    known = captured_original_resources(progress.build_id, identity, requested)
    for url in requested:
        row = receipts.get(url, {})
        stored = known.get(url, {})
        if row.get("status") == "CAPTURED" and (row["sha256"], row["bytes"]) != (stored.get("sha256"), stored.get("bytes")):
            raise ValueError("Broschürendatei fehlt im Originalarchiv")
    receipts.update({url: entry for url, entry in known.items() if url not in receipts})
    pending = [url for url in requested if url not in receipts]
    for start in range(0, len(pending), 16):
        batch = pending[start : start + 16]
        progress.verify()
        with TemporaryDirectory(prefix="original-booklets-", dir=directory) as archive:
            result = collect_public_resources(batch, archive)
            successful = {entry["url"]: entry for entry in result if entry["status"] == "CAPTURED"}
            progress.verify(lock=True)
            if successful:
                store_original_resource_batch(progress.build_id, identity, archive, successful)
            receipts.update({entry["url"]: entry for entry in result})
            progress.save("SOURCE_RESOURCES", linked_booklets=state)


def prepare_linked_booklets(progress, directory):
    pages = progress.state["source"]["pages"]
    internal = {urldefrag(url)[0] for page in pages for url in [page["url"], *page.get("aliases", [])]}
    urls = sorted({url for page in pages for url in linked_booklets(page)} - internal)
    if not urls:
        return
    identity = inventory_digest({"linked_booklets": 1, "source": inventory_digest(progress.state["source"]), "urls": urls})
    previous = progress.state.get("linked_booklets", {})
    state = {"archive_identity": identity, "documents": {}, "resources": {}}
    if previous.get("archive_identity") == identity:
        state = {**previous, "documents": {}, "resources": dict(previous["resources"])}
    state = original_resource_round(state, progress.state)
    resources = state["resources"]
    collect_booklet_resources(progress, directory, state, urls)
    for url in urls:
        entry = resources[url]
        document = {"url": url, "status": entry["status"]}
        if entry["status"] == "CAPTURED":
            content = booklet_bytes(progress, identity, entry)
            document.update(booklet_document(content, entry["content_type"], entry["final_url"]), document_sha256=entry["sha256"])
        state["documents"][url] = document
    configs = [doc["config"] for doc in state["documents"].values() if doc["status"] == "FLIP_PDF"]
    collect_booklet_resources(progress, directory, state, configs)
    for url, document in state["documents"].items():
        if document["status"] != "FLIP_PDF":
            continue
        config = resources[document["config"]]
        if config["status"] != "CAPTURED":
            document["status"] = "CONFIG_UNAVAILABLE"
            continue
        message = Message()
        message["Content-Type"] = config["content_type"]
        data = booklet_bytes(progress, identity, config)
        try:
            content = script_text(data, message)
            document.update(booklet_contents(content, resources[url]["final_url"]), config_sha256=config["sha256"])
        except (ValueError, KeyError, TypeError, AttributeError, LookupError, RecursionError) as error:
            document.update(status="CONFIG_UNCONFIRMED", reason=str(error)[:500])
    assets = set()
    for document in state["documents"].values():
        if "actions" in document:
            assets.update(document["page_image_candidates"])
            assets.update(document["fallback_links"])
            for row in document["actions"]:
                assets.update(urldefrag(target)[0] for target in row["targets"] if urlsplit(target).scheme in {"http", "https"})
    collect_booklet_resources(progress, directory, state, assets)
    verify_booklet_media(state, lambda receipt: booklet_bytes(progress, identity, receipt))
    if previous != state:
        progress.save("SOURCE_RESOURCES", linked_booklets=state)
