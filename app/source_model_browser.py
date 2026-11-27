import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.source_audit_archive import release_original_archive
from app.source_audit_execution import original_archive_available
from app.source_audit_receipt import OriginalRenderFailure, original_audit_receipt
from app.source_audit_storage import store_original_audit, stored_original_audit
from app.source_browser_round import original_browser_round
from app.source_function_execution import remove_function_request
from app.source_function_files import function_payload_bytes, publish_function_payload
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt
from app.source_model_labels import model_viewer_evidence_binding, printed_model_evidence
from app.source_model_observation import model_control_observation
from app.source_model_replay import collect_viewer_dependencies, model_replay_archive, model_replay_targets
from app.source_model_visible_labels import archive_visible_model_frames, prepare_visible_model_labels


def run_model_browser(progress, workspace):
    targets = model_replay_targets(progress.state)
    if not targets:
        return
    documents = progress.state["linked_model_documents"]["documents"]
    resources = progress.state["linked_model_assets"]["resources"]
    bindings = {}
    for url, models in targets.items():
        document = documents[url]
        printed = printed_model_evidence([resources[model] for model in models], progress.state, document.get("model_information", {}).get("name"))
        bindings[url] = model_viewer_evidence_binding(document, models, printed)
    archive_scope = progress.state["linked_model_documents"]["archive_identity"]
    source = inventory_digest({"documents": archive_scope, "viewers": bindings})
    prior = progress.state.get("linked_model_browser", {})
    if prior.get("source_sha256") == source:
        state = dict(prior)
    else:
        previous = prior.get("pages", {}) if prior.get("documents") == archive_scope else {}
        pages = {url: row for url, row in previous.items() if url in bindings and row.get("binding") == bindings[url] and "failure" not in row}
        state = {"source_sha256": source, "documents": archive_scope, "pages": pages, "unavailable": {}, "current": None}
    requests, responses = browser_directories()
    state = original_browser_round(state, progress.state)
    if state.get("complete"):
        return
    prepare_visible_model_labels(progress, state)
    for address, models in targets.items():
        document = documents[address]
        identity = bindings[address]
        if address in state["pages"]:
            continue
        page = {"url": address, "title": document["title"], "language": document["html_language"], "text": [], "links": [], "media": []}
        page.update(document_sha256=document["document_sha256"], model_viewer=True)
        current = state.get("current")
        if current is None:
            current = {"id": secrets.token_hex(16), "page_index": 0, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
            state.update(current=current, address=address, archive=None)
            progress.save("SOURCE_RESOURCES", linked_model_browser=state)
        if state["address"] != address:
            raise ValueError("Offener Originalbrowser-Auftrag gehört zu einer anderen 3D-Ansicht")
        identifier = current["id"]
        if not state.get("archive") or not original_archive_available(requests, identifier, state["archive"]):
            state["archive"] = model_replay_archive(progress, requests, identifier, identity, address, models)
            progress.save("SOURCE_RESOURCES", linked_model_browser=state)
        archive = state["archive"]
        response = responses / (identifier + ".json")
        if response.exists() or response.is_symlink():
            proof = read_function_receipt(response)
            try:
                views = original_audit_receipt(proof, current, progress.build_id, identity, archive, page, responses)
            except OriginalRenderFailure as error:
                views = []
                state["pages"][address] = {
                    "binding": identity,
                    "manifest_sha256": archive["sha256"],
                    "failure": str(error)[:2000],
                    "evidence_sha256": inventory_digest(proof),
                    "model_responses": [],
                }
                state["round"] = 0
            if views and collect_viewer_dependencies(progress, address, views, workspace, state["unavailable"]):
                state["round"] = state.get("round", 0) + 1
                if state["round"] > 16:
                    raise ValueError("Verlinkte 3D-Ansicht benötigt eine Klärung fortlaufend neuer Laufzeitabhängigkeiten: " + address)
            elif views:
                progress.verify(lock=True)
                record = store_original_audit(progress.build_id, identity, 0, current, page, views)
                record.pop("findings")
                recorded = []
                checked_at = datetime.fromisoformat(proof["checked_at"])
                for view, image in views:
                    observed = {entry["url"]: entry["sha256"] for entry in view["requests"] if entry["status"] == "ARCHIVED"}
                    details = model_control_observation(view, document, documents, current, responses, checked_at, image)
                    recorded.append({**details, "models_loaded": all(observed.get(url) == sha for url, sha in models.items())})
                record.update(binding=identity, manifest_sha256=archive["sha256"], model_responses=recorded)
                if recorded[0]["controls_confirmed"] and recorded[0]["models_loaded"]:
                    frames = archive_visible_model_frames(progress, document, models, views[0][0], current, responses, checked_at, identity)
                    if frames:
                        record["visible_frames"] = frames
                state["pages"][address] = record
                state["round"] = 0
            state.update(current=None, archive=None)
            progress.save("SOURCE_RESOURCES", linked_model_browser=state)
            remove_function_request(requests, identifier)
            release_original_archive(requests, identifier)
            raise JobDeferred("SOURCE_AUDIT_DEPENDENCIES", 1)
        if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
            raise ValueError("Originalbrowser-Auftrag für verlinkte 3D-Ansicht ist abgelaufen: " + address)
        payload = {
            "source_sha256": identity,
            "archive_id": identifier,
            "manifest_sha256": archive["sha256"],
            "document_sha256": document["document_sha256"],
            "url": address,
            "aliases": [document["final_url"]],
            "models": [{"url": url, "sha256": sha} for url, sha in models.items()],
        }
        digest = hashlib.sha256(function_payload_bytes(payload)).hexdigest()
        if current.get("payload_sha256", digest) != digest or publish_function_payload(requests, identifier, payload) != digest:
            raise ValueError("Originalbrowser-Auftrag für die verlinkte 3D-Ansicht wurde verändert")
        if not current.get("payload_sha256"):
            current["payload_sha256"] = digest
            progress.save("SOURCE_RESOURCES", linked_model_browser=state)
        publish_browser_request(requests, identifier, {"kind": "original-audit", "build_id": progress.build_id, **current})
        raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
    for address, record in state["pages"].items():
        identity = bindings[address]
        if "failure" not in record:
            stored_original_audit(progress.build_id, identity, 0, record)
    state["complete"] = True
    progress.save("SOURCE_RESOURCES", linked_model_browser=state)


def prepare_model_browser(progress, workspace):
    try:
        run_model_browser(progress, workspace)
    except (KeyError, OSError, TypeError, ValueError) as error:
        database.session.rollback()
        state = dict(progress.state.get("linked_model_browser", {}))
        if current := state.get("current"):
            requests, _ = browser_directories()
            remove_function_request(requests, current["id"])
            release_original_archive(requests, current["id"])
            state.update(current=None, archive=None)
            progress.save("SOURCE_RESOURCES", linked_model_browser=state)
        raise ValueError("Browserprüfung der verlinkten Originalansicht benötigt eine Klärung: " + str(error)) from error
