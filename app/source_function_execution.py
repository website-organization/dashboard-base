import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from app.function_result_protocol import validate_function_results
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.presentation_context import presentation_paths
from app.preview_address import preview_url
from app.source_function_access import source_function_authorization
from app.source_function_catalogs import source_function_catalogs
from app.source_function_cleanup import remove_function_request
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_execution_state import function_execution_context, save_function_execution
from app.source_function_failure import failed_function_execution
from app.source_function_files import function_payload_bytes, publish_function_payload, resumed_function_payload
from app.source_function_forms import source_function_forms
from app.source_function_payload import source_function_payload
from app.source_function_receipt import read_function_receipt, source_function_receipt
from app.source_function_review import source_function_review_error, validate_source_function_review
from app.source_function_tours import source_function_tours
from app.website_validation import SiteValidationError


def run_source_function_checks(build, customer, publication):
    if "source_function_policy" not in (build.review or {}):
        return
    if not build.update_request_id and source_function_review_error(build, publication) is None:
        return
    inventory, plans, execution = function_execution_context(build, publication)
    save_function_execution(build, execution)
    requests, responses = browser_directories()
    if not set(execution["pages"]) <= {str(page["source_page"]) for page in inventory["pages"]}:
        raise ValueError("Automatischer Funktionsnachweis enthält fremde Originalseiten")
    for page in inventory["pages"]:
        key = str(page["source_page"])
        if key in execution.get("failures", {}):
            continue
        plan = plans[key]
        if key in execution["pages"]:
            try:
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
            except (ValueError, KeyError, TypeError, OSError) as error:
                execution.setdefault("failures", {})[key] = {"path": page["path"], "code": "cached-proof-invalid", "message": str(error)[:4000]}
                save_function_execution(build, execution)
                continue
        current = execution["current"]
        if current and current["page_index"] != page["source_page"]:
            raise ValueError("Aktiver Browserauftrag gehört zu einer anderen eigenen Originalseite")
        if current:
            response = responses / (current["id"] + ".json")
            if response.is_symlink():
                failed_function_execution(build, execution, current, page["path"], "Browsernachweis darf keine Verknüpfung sein", requests)
                continue
            if response.exists():
                receipt = None
                try:
                    receipt = read_function_receipt(response)
                    result = source_function_receipt(receipt, current, build.id, plan, inventory, page)
                except SiteValidationError as error:
                    execution.setdefault("partial_pages", {})[key] = receipt
                    failed_function_execution(build, execution, current, page["path"], error, requests, repairable=True)
                    continue
                except (ValueError, TypeError, KeyError, OSError) as error:
                    if receipt is not None:
                        execution.setdefault("partial_pages", {})[key] = receipt
                    failed_function_execution(build, execution, current, page["path"], error, requests)
                    continue
                execution["pages"][key], execution["current"] = result, None
                execution.pop("last_failure", None)
                save_function_execution(build, execution)
                remove_function_request(requests, current["id"])
                continue
            if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
                failed_function_execution(build, execution, current, page["path"], "Gültigkeitsdauer des Browserauftrags überschritten", requests)
                continue
        try:
            payload = source_function_payload(build, inventory, plan, page)
            execution.update(build.review["function_execution"])
        except (ValueError, KeyError, TypeError, OSError) as error:
            execution.setdefault("failures", {})[key] = {"path": page["path"], "code": "check-not-executable", "message": str(error)[:4000]}
            save_function_execution(build, execution)
            continue
        try:
            if current is None:
                attempts = execution["attempts"].get(key, 0)
                if attempts >= 2:
                    execution.setdefault("failures", {})[key] = {"path": page["path"], "code": "browser-attempts-exhausted"}
                    save_function_execution(build, execution)
                    continue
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
        except (ValueError, KeyError, TypeError, OSError) as error:
            if current:
                failed_function_execution(build, execution, current, page["path"], error, requests)
            else:
                execution.setdefault("failures", {})[key] = {
                    "path": page["path"],
                    "code": "browser-request-unavailable",
                    "message": str(error)[:4000],
                }
                save_function_execution(build, execution)
            continue
        raise JobDeferred("SOURCE_FUNCTIONS_PENDING", 3)
    issues = [issue for failure in execution.get("failures", {}).values() for issue in failure.get("issues", [failure])]
    issues.extend(issue for values in execution.get("contract_findings", {}).values() for issue in values)
    if issues:
        raise SiteValidationError({"step": "browser", "issues": issues})
    proof = {"policy": 1, "status": "PASSED", **execution["identity"], "pages": execution["pages"]}
    validate_source_function_review(build.review, proof, build.id, publication)
    execution["current"] = None
    save_function_execution(build, execution, proof)
