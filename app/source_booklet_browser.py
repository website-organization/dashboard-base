import secrets
from datetime import UTC, datetime, timedelta

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.source_audit_archive import release_original_archive
from app.source_audit_execution import original_archive_available
from app.source_audit_receipt import OriginalRenderFailure, original_audit_receipt
from app.source_audit_storage import store_original_audit, stored_original_audit
from app.source_booklet_actions import booklet_runtime_variants, booklet_targets
from app.source_booklet_replay import booklet_binding, booklet_navigation, booklet_replay_archive
from app.source_browser_round import original_browser_round
from app.source_function_execution import remove_function_request
from app.source_function_files import publish_function_payload
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt
from app.source_model_replay import collect_viewer_dependencies


def prepare_booklet_browser(progress, workspace):
    archive = progress.state.get("linked_booklets", {})
    targets = {url: doc for url, doc in archive.get("documents", {}).items() if doc.get("status") == "FLIP_PDF" and doc.get("pages")}
    if not targets:
        return
    bindings = {url: booklet_binding(doc, archive) for url, doc in targets.items()}
    scope = inventory_digest(bindings)
    state = dict(progress.state.get("linked_booklet_browser", {}))
    requests, responses = browser_directories()
    if state.get("source_sha256") != scope:
        if old := state.get("current"):
            remove_function_request(requests, old["id"])
            release_original_archive(requests, old["id"])
        pages = {
            url: row
            for url, row in state.get("pages", {}).items()
            if url in bindings and row.get("binding") == bindings[url] and "failure" not in row
        }
        for url, row in pages.items():
            stored_original_audit(progress.build_id, bindings[url], 0, row)
        state = {"source_sha256": scope, "pages": pages, "unavailable": {}, "current": None}
    state = original_browser_round(state, progress.state)
    if state.get("complete"):
        return
    for url, document in sorted(targets.items()):
        identity = bindings[url]
        if url in state["pages"]:
            continue
        runtime = inventory_digest({"booklet_runtime": identity})
        current = state.get("current")
        if current is None:
            current = {"id": secrets.token_hex(16), "page_index": 0, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
            state.update(current=current, address=url, archive=None)
            progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
        if state["address"] != url:
            raise ValueError("Offener Broschürenauftrag gehört zu einem anderen Originaldokument")
        identifier = current["id"]
        try:
            if not state.get("archive") or not original_archive_available(requests, identifier, state["archive"]):
                state["archive"] = booklet_replay_archive(progress, requests, identifier, identity, archive, document, runtime)
                progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
            manifest = state["archive"]
            response = responses / (identifier + ".json")
            if not response.exists() and not response.is_symlink():
                if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
                    raise ValueError("Originalbrowser-Auftrag für die Blätterbroschüre ist abgelaufen")
                payload = {
                    "source_sha256": identity,
                    "archive_id": identifier,
                    "manifest_sha256": manifest["sha256"],
                    "document_sha256": document["document_sha256"],
                    "url": url,
                    "aliases": [archive["resources"][url]["final_url"]],
                    "booklet_pages": document["page_image_candidates"],
                    "booklet_actions": booklet_targets(document),
                }
                digest = publish_function_payload(requests, identifier, payload)
                if current.get("payload_sha256", digest) != digest:
                    raise ValueError("Broschürenauftrag wurde nach seiner Beauftragung verändert")
                if "payload_sha256" not in current:
                    current["payload_sha256"] = digest
                    progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
                publish_browser_request(requests, identifier, {"kind": "original-audit", "build_id": progress.build_id, **current})
                raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
            proof = read_function_receipt(response)
            page = {"url": url, "document_sha256": document["document_sha256"], "text": [], "links": [], "media": [], "booklet_viewer": True}
            try:
                views = original_audit_receipt(proof, current, progress.build_id, identity, manifest, page, responses)
            except OriginalRenderFailure as error:
                state["pages"][url] = {"binding": identity, "failure": str(error)[:2000]}
                views = []
            unavailable = state["unavailable"].setdefault(url, {})
            variants = booklet_runtime_variants(document, views)
            if views and collect_viewer_dependencies(progress, url, views, workspace, unavailable, runtime_identity=runtime, media_variants=variants):
                state["round"] = state.get("round", 0) + 1
                if state["round"] > 16:
                    raise ValueError("Broschüre benötigt eine Klärung fortlaufend neuer Laufzeitabhängigkeiten")
            elif views:
                checked = datetime.fromisoformat(proof["checked_at"])
                navigation = [booklet_navigation(view, document, archive, current, checked) for view, _ in views]
                progress.verify(lock=True)
                record = store_original_audit(progress.build_id, identity, 0, current, page, views)
                record.pop("findings")
                state["pages"][url] = {**record, "binding": identity, "navigation": navigation}
            if url in state["pages"]:
                state["round"] = 0
        except (OSError, TypeError, KeyError, ValueError):
            database.session.rollback()
            state.update(current=None, archive=None)
            progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
            remove_function_request(requests, identifier)
            release_original_archive(requests, identifier)
            raise
        state.update(current=None, archive=None)
        progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
        remove_function_request(requests, identifier)
        release_original_archive(requests, identifier)
        raise JobDeferred("SOURCE_AUDIT_DEPENDENCIES", 1)
    for url, row in state["pages"].items():
        if "failure" not in row:
            stored_original_audit(progress.build_id, bindings[url], 0, row)
    state["complete"] = True
    progress.save("SOURCE_RESOURCES", linked_booklet_browser=state)
