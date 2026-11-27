import hashlib
import os
import secrets
import stat

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories
from app.source_audit_archive import owned_audit_directory, publish_original_archive, release_original_archive
from app.source_audit_page import capture_original_page
from app.source_audit_storage import stored_original_audit
from app.source_errors import SourceUnavailable
from app.source_function_cleanup import remove_function_request
from app.source_function_inventory import inventory_digest
from app.source_interaction_program import interaction_program_sha256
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
        "policy": 4,
        "interaction_program_sha256": interaction_program_sha256(),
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
    round_number = progress.state.get("pipeline", {}).get("round", 0)
    if state.get("attempt_round") is None or state.get("failures") and state.get("attempt_round") != round_number:
        for key in state.get("failures", {}):
            state["attempts"].pop(key, None)
        state.update(attempt_round=round_number, failures={})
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
            try:
                stored_original_audit(progress.build_id, digest, index, state["pages"][key])
                if state["pages"][key].get("interaction_complete") is True:
                    continue
            except (ValueError, TypeError, KeyError, OSError):
                state["pages"].pop(key, None)
                state["complete"] = False
        if key in state.get("failures", {}):
            continue
        try:
            capture_original_page(progress, state, source, index, page, requests, responses)
        except (ValueError, TypeError, KeyError, OSError, SourceUnavailable) as error:
            database.session.rollback()
            current = state.get("current")
            if current:
                remove_function_request(requests, current["id"])
            state["current"] = None
            state["pages"].pop(key, None)
            state.setdefault("failures", {})[key] = {"url": page["url"], "reason": str(error)[:2000]}
            progress.save("SOURCE_AUDIT", original_audit=state)
    if state.get("failures"):
        reasons = [entry["url"] + ": " + entry["reason"] for entry in state["failures"].values()]
        raise SourceFunctionUnavailable("Originalbrowser-Befunde: " + "; ".join(reasons)[:4000])
    if any(summary.get("interaction_complete") is not True for summary in state["pages"].values()):
        progress.save("SOURCE_AUDIT", original_audit=state)
        raise JobDeferred("SOURCE_INTERACTIONS_PENDING", 1)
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
