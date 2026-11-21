import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta

from app.function_map_protocol import requested_function_maps
from app.function_result_protocol import validate_function_results
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.presentation_context import presentation_paths
from app.preview_address import preview_url
from app.source_function_access import source_function_authorization
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_execution_state import function_execution_context, save_function_execution
from app.source_function_files import function_payload_bytes, publish_function_payload, resumed_function_payload
from app.source_function_forms import source_function_forms
from app.source_function_inventory import inventory_digest
from app.source_function_receipt import read_function_receipt, source_function_receipt
from app.source_function_review import source_function_review_error, validate_source_function_review
from app.source_function_tours import source_function_tours
from app.source_information_scope import source_information_scope


def remove_function_request(directory, identifier):
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("Ungültige eigene Funktionsauftragskennung")
    for suffix in [".json", ".functions", ".functions.pending"]:
        (directory / (identifier + suffix)).unlink(missing_ok=True)


def failed_function_execution(build, execution, current, path, message, requests):
    remove_function_request(requests, current["id"])
    execution["current"] = None
    execution["last_failure"] = {"path": path, "message": str(message)[:2000]}
    save_function_execution(build, execution)
    raise ValueError("Originalfunktionsprüfung fehlgeschlagen auf " + path + ": " + str(message)[:1000])


def run_source_function_checks(build, customer, publication):
    if build.update_request_id or "source_function_policy" not in (build.review or {}):
        return
    if source_function_review_error(build, publication) is None:
        return
    inventory, plans, execution = function_execution_context(build, publication)
    requests, responses = browser_directories()
    required = {str(page["source_page"]) for page in inventory["pages"]}
    if not set(execution["pages"]) <= required:
        raise ValueError("Automatischer Funktionsnachweis enthält fremde Originalseiten")
    for page in inventory["pages"]:
        key = str(page["source_page"])
        plan = plans[key]
        if key in execution["pages"]:
            checked = validate_function_results(
                execution["pages"][key],
                plan,
                inventory,
                page,
                tours=source_function_tours(build.review, plan, page),
                downloads=source_function_downloads(build.review, plan, page),
                forms=source_function_forms(build.review, plan, page),
                catalogs=source_function_catalogs(build.review, plan, page, build.id),
                collections=source_function_collections(build.review, plan, page),
                presentation_paths=presentation_paths(build.review, page),
            )
            if checked["status"] != "PASSED":
                raise ValueError("Gespeicherter Originalfunktionsnachweis ist nicht vollständig bestanden")
            continue
        current = execution["current"]
        if current and current["page_index"] != page["source_page"]:
            raise ValueError("Aktiver Browserauftrag gehört zu einer anderen eigenen Originalseite")
        if current:
            response = responses / (current["id"] + ".json")
            if response.is_symlink():
                failed_function_execution(build, execution, current, page["path"], "Browsernachweis darf keine Verknüpfung sein", requests)
            if response.exists():
                try:
                    result = source_function_receipt(read_function_receipt(response), current, build.id, plan, inventory, page)
                except (ValueError, TypeError, KeyError, OSError) as error:
                    failed_function_execution(build, execution, current, page["path"], error, requests)
                execution["pages"][key], execution["current"] = result, None
                execution.pop("last_failure", None)
                save_function_execution(build, execution)
                remove_function_request(requests, current["id"])
                continue
            if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
                failed_function_execution(build, execution, current, page["path"], "Gültigkeitsdauer des Browserauftrags überschritten", requests)
        payload = {
            "source_sha256": inventory["source_sha256"],
            "plan_sha256": inventory_digest(plan),
            "path": page["path"],
            "cases": plan["cases"],
            "information": source_information_scope(build.review, page),
        }
        paths = presentation_paths(build.review, page)
        if paths is not None:
            payload["presentation"] = {"policy": 1, "paths": paths}
        tours = source_function_tours(build.review, plan, page)
        if tours:
            payload["tours"] = tours
        downloads = source_function_downloads(build.review, plan, page)
        if downloads:
            payload["downloads"] = downloads
        forms = source_function_forms(build.review, plan, page)
        if forms:
            payload["forms"] = forms
        maps = requested_function_maps(plan, page)
        if maps:
            payload["maps"] = maps
        catalogs = source_function_catalogs(build.review, plan, page, build.id)
        if catalogs:
            payload["catalogs"] = catalogs
        collections = source_function_collections(build.review, plan, page)
        if collections:
            payload["collections"] = collections
        if current is None:
            attempts = execution["attempts"].get(key, 0)
            if attempts >= 2:
                raise ValueError("Originalfunktionsprüfung benötigt eine gezielte Korrektur: " + page["path"])
            current = {
                "id": secrets.token_hex(16),
                "page_index": page["source_page"],
                "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
                "payload_sha256": hashlib.sha256(function_payload_bytes(payload)).hexdigest(),
            }
            execution["current"] = current
            execution["attempts"][key] = attempts + 1
            save_function_execution(build, execution)
        else:
            payload = resumed_function_payload(payload, current["payload_sha256"])
        if publish_function_payload(requests, current["id"], payload) != current["payload_sha256"]:
            raise ValueError("Originalfunktions-Prüfprogramm wurde seit seiner Beauftragung geändert")
        request = {
            "kind": "source-functions",
            "id": current["id"],
            "build_id": build.id,
            "page_index": page["source_page"],
            "slug": customer.slug,
            "origin": preview_url(customer.slug),
            "authorization": source_function_authorization(build, customer, publication, current),
            "expires_at": current["expires_at"],
            "payload_sha256": current["payload_sha256"],
        }
        publish_browser_request(requests, current["id"], request)
        raise JobDeferred("SOURCE_FUNCTIONS_PENDING", 3)
    proof = {"policy": 1, "status": "PASSED", **execution["identity"], "pages": execution["pages"]}
    validate_source_function_review(build.review, proof, build.id, publication)
    execution["current"] = None
    save_function_execution(build, execution, proof)
