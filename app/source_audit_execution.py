import hashlib
import os
import secrets
import stat
from datetime import UTC, datetime, timedelta

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.source_audit_archive import owned_audit_directory, publish_original_archive, release_original_archive
from app.source_audit_dependencies import prepare_original_dependencies
from app.source_audit_receipt import original_audit_receipt
from app.source_audit_storage import store_original_audit, stored_original_audit
from app.source_catalog_observations import original_catalog_targets
from app.source_errors import SourceUnavailable
from app.source_function_execution import remove_function_request
from app.source_function_files import function_payload_bytes, publish_function_payload
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt
from app.source_observation_pages import refresh_original_observation_pages
from app.source_preservation import SourceFunctionUnavailable


def original_archive_available(requests, identifier, archive):
    path = owned_audit_directory(requests, identifier) / "index.json"
    if not path.exists():
        return False
    attributes = path.lstat()
    if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o640:
        raise ValueError("Originalbrowser-Archivindex besitzt ungültige Zugriffsrechte")
    if attributes.st_size > 4 * 1024 * 1024 or hashlib.sha256(path.read_bytes()).hexdigest() != archive.get("sha256"):
        raise ValueError("Originalbrowser-Archivindex wurde seit der Beauftragung verändert")
    return True


def run_original_audit(progress):
    source = progress.state["source"]
    digest = inventory_digest(source)
    resources = progress.state.get("original_resources", {})
    if resources.get("source_sha256") != digest or resources.get("coverage_complete") is not True:
        raise ValueError("Originalbrowser benötigt den aktuellen vollständig abgearbeiteten Dateibestand")
    identity = {
        "policy": 2,
        "source_sha256": digest,
        "resources_sha256": inventory_digest(resources),
        "capture_mode": "ARCHIVED_RESPONSE_BODIES",
        "limitations": ["ORIGINAL_RESPONSE_HEADERS_AND_SESSIONS_NOT_REPLAYED", "INTERACTION_STATES_REQUIRE_SEPARATE_PROOF"],
    }
    prior = progress.state.get("original_audit", {})
    compatible = all(prior.get(key) == value for key, value in identity.items())
    state = (
        dict(prior)
        if compatible
        else {
            **identity,
            "id": secrets.token_hex(16),
            "pages": {},
            "current": None,
            "attempts": {},
            "resume_stage": progress.state.get("stage", "SOURCE_FILES_READY"),
        }
    )
    state["pages"], state["attempts"] = dict(state["pages"]), dict(state["attempts"])
    requests, responses = browser_directories()
    if refresh_original_observation_pages(progress, state, source) and state["current"]:
        remove_function_request(requests, state["current"]["id"])
        state["attempts"].pop(str(state["current"]["page_index"]), None)
        state["current"] = None
    if not state.get("complete") and (not state.get("archive") or not original_archive_available(requests, state["id"], state["archive"])):
        progress.save("SOURCE_AUDIT", original_audit=state)
        state["archive"] = publish_original_archive(requests, state["id"], progress.build_id, digest)
        progress.save("SOURCE_AUDIT", original_audit=state)
    if not set(state["pages"]) <= {str(index) for index in range(len(source["pages"]))}:
        raise ValueError("Originalbrowser enthält Nachweise fremder Originalseiten")
    for index, page in enumerate(source["pages"]):
        key = str(index)
        if key in state["pages"]:
            stored_original_audit(progress.build_id, digest, index, state["pages"][key])
            continue
        current = state["current"]
        if current and current["page_index"] != index:
            raise ValueError("Aktiver Originalbrowser-Auftrag gehört zu einer anderen Originalseite")
        if current:
            response = responses / (current["id"] + ".json")
            if response.exists() or response.is_symlink():
                proof = read_function_receipt(response)
                views = original_audit_receipt(proof, current, progress.build_id, digest, state["archive"], page, responses)
                prepare_original_dependencies(progress, state, current, views, requests)
                progress.verify(lock=True)
                state["pages"][key] = store_original_audit(progress.build_id, digest, index, current, page, views)
                state["current"] = None
                progress.save("SOURCE_AUDIT", original_audit=state)
                remove_function_request(requests, current["id"])
                continue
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
    if not state.get("complete"):
        state["complete"], state["original_inventory_approved"] = True, False
        progress.save("SOURCE_DOM_READY", original_audit=state)
    release_original_archive(requests, state["id"])
    return state


def prepare_original_audit(progress):
    try:
        return run_original_audit(progress)
    except (ValueError, TypeError, KeyError, OSError, SourceUnavailable) as error:
        database.session.rollback()
        state = dict(progress.state.get("original_audit", {}))
        current = state.get("current")
        if current:
            remove_function_request(browser_directories()[0], current["id"])
            state["current"] = None
        progress.save("SOURCE_REVIEW", original_audit=state, source_review=str(error)[:2000], source_review_step="original_verification")
        raise SourceFunctionUnavailable("Originalbrowser benötigt eine Klärung: " + str(error)) from error
