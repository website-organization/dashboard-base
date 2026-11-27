from datetime import UTC, datetime, timedelta
from flask import current_app
import json
import os
import re
import stat

from app.database import database
from app.function_attestations import collect_function_attestations
from app.function_case_failure import failed_case_expectation
from app.function_catalog_protocol import requested_function_catalogs
from app.function_collection_protocol import requested_function_collections
from app.function_download_protocol import requested_function_downloads
from app.function_form_protocol import requested_function_forms
from app.function_result_protocol import validate_function_results
from app.function_tour_protocol import requested_function_tours
from app.models import WebsiteBuild
from app.presentation_context import presentation_paths
from app.presentation_failed import retain_failed_presentation
from app.presentation_failure_details import presentation_failure_details
from app.source_collection_failures import collection_failure_details
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_tours import source_function_tours
from app.website_validation import SiteValidationError


def function_failure_details(proof, plan):
    expected = {case["id"]: case for case in plan["cases"]}
    details = []
    for view in proof.get("views", []):
        if not isinstance(view, dict) or type(view.get("width")) is not int or view["width"] not in {1440, 390}:
            continue
        for result in view.get("cases", []):
            if not isinstance(result, dict) or result.get("id") not in expected or result.get("status") != "FAILED":
                continue
            error = result.get("error")
            if isinstance(error, str) and re.fullmatch(r"FUNCTION_[A-Z_]{1,60}", error):
                details.append(f"{result['id']} ({view['width']}px): {error}" + failed_case_expectation(result, expected))
        checks = view.get("checks")
        if isinstance(checks, dict):
            details.extend(str(reason) for reason in view.get("information_failures", []) if isinstance(reason, str))
            reason = view.get("information_error")
            if checks.get("information") == "FAILED" and isinstance(reason, str) and re.fullmatch(r"FUNCTION_[A-Z_]{1,60}", reason):
                details.append(f"{reason} ({view['width']}px)" + presentation_failure_details(view))
            details.extend(
                f"{name} ({view['width']}px)" for name in ["navigation", "layout", "resources", "information"] if checks.get(name) == "FAILED"
            )
    return "; ".join(details)


def read_function_receipt(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != current_app.config["MOCK_BROWSER_UID"] or attributes.st_mode & 0o027:
            raise ValueError("Automatischer Funktionsnachweis benötigt eine geschützte eigene Browserdatei")
        if not 0 < attributes.st_size <= 4 * 1024 * 1024:
            raise ValueError("Automatischer Funktionsnachweis überschreitet die Dateigrenze")
        content = source.read(4 * 1024 * 1024 + 1)
        if len(content) != attributes.st_size:
            raise ValueError("Automatischer Funktionsnachweis wurde während des Lesens verändert")
    return json.loads(content)


def source_function_receipt(proof, current, build_id, plan, inventory, page):
    fields = {"id", "build_id", "page_index", "source_sha256", "plan_sha256", "checked_at", "views", "status", "error"}
    if not isinstance(proof, dict) or set(proof) != fields:
        raise ValueError("Vollständiger eigener Browser-Funktionsnachweis fehlt")
    identity = {"id": current["id"], "build_id": build_id, "page_index": page["source_page"]}
    if any(proof[name] != value for name, value in identity.items()) or type(proof["build_id"]) is not int or type(proof["page_index"]) is not int:
        raise ValueError("Browser-Funktionsnachweis gehört zu einer anderen eigenen Seite oder einem anderen Build")
    if not isinstance(proof["checked_at"], str) or not 0 < len(proof["checked_at"]) <= 100:
        raise ValueError("Browser-Funktionsnachweis besitzt keine begrenzte Ausführungszeit")
    checked_at = datetime.fromisoformat(proof["checked_at"])
    expires = datetime.fromisoformat(current["expires_at"])
    now = datetime.now(UTC)
    if checked_at.tzinfo is None or not expires - timedelta(minutes=15) <= checked_at <= min(expires, now + timedelta(seconds=5)):
        raise ValueError("Browser-Funktionsnachweis gehört nicht zur gültigen Auftragslaufzeit")
    if proof["status"] == "FAILED":
        if not isinstance(proof["error"], str) or not re.fullmatch(r"FUNCTION_[A-Z_]{1,60}", proof["error"]):
            raise ValueError("Fehlgeschlagene Browserprüfung besitzt keinen eindeutigen begrenzten Fehler")
        retained_issues = []
        try:
            retain_failed_presentation(proof, current, build_id, plan, inventory, page, checked_at)
        except (ValueError, KeyError, TypeError, OSError) as error:
            retained_issues.append({"path": page["path"], "code": "check-not-executable", "check": "presentation", "message": str(error)[:2000]})
        details = function_failure_details(proof, plan)
        if any(view.get("collection_failures") for view in proof.get("views", []) if isinstance(view, dict)):
            review = database.session.get(WebsiteBuild, build_id).review
            details = "; ".join([*collection_failure_details(proof, plan, page, review), details]).strip("; ")
        issue = {"path": page["path"], "code": proof["error"], "message": details, "request_id": current["id"]}
        build = database.session.get(WebsiteBuild, build_id)
        findings = collect_function_attestations(proof, current, build, plan, page, checked_at, partial=True)
        raise SiteValidationError({"step": "browser", "issues": [issue, *retained_issues, *findings]})
    if proof["status"] != "PASSED" or proof["error"] is not None:
        raise ValueError("Browser-Funktionsprüfung hat keinen eindeutigen erfolgreichen Abschluss")
    result = {name: proof[name] for name in ["source_sha256", "plan_sha256", "views"]}
    requested_tours, requested_downloads = requested_function_tours(plan, page), requested_function_downloads(plan, page)
    requested_forms = requested_function_forms(plan, page)
    requested_catalogs = requested_function_catalogs(plan, page)
    requested_collections = requested_function_collections(plan, page)
    build = database.session.get(WebsiteBuild, build_id)
    review = build.review
    findings = collect_function_attestations(proof, current, build, plan, page, checked_at)
    tours = source_function_tours(review, plan, page) if requested_tours else []
    downloads = source_function_downloads(review, plan, page) if requested_downloads else []
    forms = source_function_forms(review, plan, page) if requested_forms else []
    catalogs = source_function_catalogs(review, plan, page, build_id) if requested_catalogs else []
    collections = source_function_collections(review, plan, page) if requested_collections else []
    checked = validate_function_results(
        result,
        plan,
        inventory,
        page,
        tours=tours,
        require_image_comparison=False,
        downloads=downloads,
        require_download_comparison=False,
        forms=forms,
        require_form_comparison=False,
        catalogs=catalogs,
        collections=collections,
        presentation_paths=presentation_paths(review, page),
        require_presentation_review=False,
    )
    if checked["status"] != "PASSED":
        findings.append({"path": page["path"], "code": "browser-incomplete", "message": str(checked)[:4000]})
    if findings:
        raise SiteValidationError({"step": "browser", "issues": findings})
    if tours or downloads or forms or presentation_paths(review, page) is not None:
        validate_function_results(
            result,
            plan,
            inventory,
            page,
            tours=tours,
            downloads=downloads,
            forms=forms,
            catalogs=catalogs,
            collections=collections,
            presentation_paths=presentation_paths(review, page),
        )
    return result
