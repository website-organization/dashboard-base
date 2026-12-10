import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from app.job_deferred import JobDeferred
from app.mock_browser_files import publish_browser_request
from app.source_audit_dependencies import prepare_original_dependencies
from app.source_audit_receipt import OriginalRenderFailure, original_audit_receipt
from app.source_audit_storage import store_original_audit
from app.source_catalog_observations import original_catalog_targets
from app.source_function_cleanup import remove_function_request
from app.source_function_files import function_payload_bytes, publish_function_payload
from app.source_function_receipt import read_function_receipt
from app.source_intent_observations import capture_complete
from app.source_interaction_resume import original_interaction_resume


def capture_original_page(progress, state, source, index, page, requests, responses):
    key, digest = str(index), state["source_sha256"]
    current = state["current"]
    if current and current["page_index"] != index:
        raise ValueError("Aktiver Originalbrowser-Auftrag gehört zu einer anderen Originalseite")
    if current:
        response = responses / (current["id"] + ".json")
        if response.exists() or response.is_symlink():
            proof = read_function_receipt(response)
            expected = {**page, "intent_capture": state.get("capture_scope") == "FUNCTION_INTENT"}
            try:
                views = original_audit_receipt(proof, current, progress.build_id, digest, state["archive"], expected, responses)
            except OriginalRenderFailure as error:
                closed = "ORIGINAL_RENDER_FAILED;" in str(error) and "Target page, context or browser has been closed" in str(error)
                if not closed or state["attempts"].get(key, 0) >= 2:
                    raise
                remove_function_request(requests, current["id"])
                state["current"] = None
                progress.save("SOURCE_AUDIT", original_audit=state)
                raise JobDeferred("SOURCE_AUDIT_PENDING", 3) from error
            prepare_original_dependencies(progress, state, current, views, requests)
            progress.verify(lock=True)
            state["pages"][key] = store_original_audit(
                progress.build_id, digest, index, current, page, views, resources_sha256=state["resources_sha256"]
            )
            if not capture_complete(state["pages"][key]):
                state["attempts"][key] = 0
            state["current"] = None
            progress.save("SOURCE_AUDIT", original_audit=state)
            remove_function_request(requests, current["id"])
            return
        if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
            raise ValueError("Originalbrowser-Auftrag ist abgelaufen: " + page["url"])
    payload = {
        "source_sha256": digest,
        "archive_id": state["id"],
        "manifest_sha256": state["archive"]["sha256"],
        "url": page["url"],
        "aliases": page.get("aliases", []),
        "document_sha256": page["document_sha256"],
        **({"catalogs": original_catalog_targets(page)} if page.get("catalog_states") else {}),
        **(
            {"capture_scope": "FUNCTION_INTENT"}
            if state.get("capture_scope") == "FUNCTION_INTENT"
            else {"interaction_resume": original_interaction_resume(progress, state, index)}
        ),
    }
    if current is None:
        attempts = state["attempts"].get(key, 0)
        if attempts >= 2:
            raise ValueError("Originalbrowser benötigt eine gezielte Korrektur: " + page["url"])
        current = {
            "id": secrets.token_hex(16),
            "page_index": index,
            "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
            "payload_sha256": hashlib.sha256(function_payload_bytes(payload)).hexdigest(),
        }
        state["current"], state["attempts"][key] = current, attempts + 1
        progress.save("SOURCE_AUDIT", original_audit=state)
    if publish_function_payload(requests, current["id"], payload) != current["payload_sha256"]:
        raise ValueError("Originalbrowser-Auftrag wurde nach seiner Beauftragung geändert")
    task = {"kind": "original-audit", "build_id": progress.build_id, **{key: current[key] for key in current}}
    publish_browser_request(requests, current["id"], task)
    raise JobDeferred("SOURCE_AUDIT_PENDING", 3)
