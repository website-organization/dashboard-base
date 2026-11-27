import re

from app.catalog_proof_contract import validate_catalog_view
from app.collection_proof_contract import validate_collection_view
from app.download_proof_contract import validate_download_view
from app.form_proof_contract import validate_form_view
from app.function_case_protocol import validate_function_plan
from app.function_catalog_protocol import requested_function_catalogs
from app.function_collection_protocol import requested_function_collections
from app.function_download_protocol import requested_function_downloads
from app.function_form_protocol import requested_function_forms
from app.function_tour_protocol import requested_function_tours
from app.panorama_proof_contract import validate_panorama_structure
from app.presentation_proof import presentation_view
from app.source_function_inventory import inventory_digest

function_widths = {1440, 390}
function_view_checks = {"navigation": "PASSED", "layout": "PASSED", "resources": "PASSED", "information": "PASSED"}


def function_result(value, scenario):
    fields = {"id", "status", "completed_steps", "failed_step", "error", "duration_ms"}
    if not isinstance(value, dict) or set(value) != fields or value["id"] != scenario["id"]:
        raise ValueError("Browserergebnis gehört nicht zum angeforderten Originalfunktionsfall")
    completed, failed, duration = value["completed_steps"], value["failed_step"], value["duration_ms"]
    if type(completed) is not int or not 0 <= completed <= len(scenario["steps"]) or type(duration) is not int or not 0 <= duration <= 600000:
        raise ValueError("Browserergebnis hat keinen gültigen ausgeführten Schrittumfang")
    if value["status"] == "PASSED":
        if completed != len(scenario["steps"]) or failed is not None or value["error"] is not None:
            raise ValueError("Erfolgreicher Browserfall hat nicht alle angeforderten Schritte bestanden")
    elif value["status"] == "FAILED":
        if type(failed) is not int or failed != completed or not isinstance(value["error"], str):
            raise ValueError("Fehlgeschlagener Browserfall hat keinen eindeutigen Fehlerpunkt")
        if not re.fullmatch(r"FUNCTION_[A-Z_]{1,60}", value["error"]):
            raise ValueError("Browserfall enthält keinen begrenzten Funktionsfehler")
    else:
        raise ValueError("Browserfall besitzt keinen eindeutigen Ausführungsstatus")
    return value


def validate_function_results(
    value,
    plan,
    inventory,
    page,
    tours=None,
    require_image_comparison=True,
    downloads=None,
    require_download_comparison=True,
    forms=None,
    require_form_comparison=True,
    catalogs=None,
    collections=None,
    presentation_paths=None,
    require_presentation_review=True,
    required_widths=None,
):
    validate_function_plan(plan, {"pages": [page]})
    fields = {"source_sha256", "plan_sha256", "views"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Vollständiger versionsgebundener Funktionsnachweis fehlt")
    if value["source_sha256"] != inventory["source_sha256"] or value["plan_sha256"] != inventory_digest(plan):
        raise ValueError("Funktionsnachweis gehört zu einem anderen Originalstand oder Prüfprogramm")
    views = value["views"]
    expected_widths = function_widths if required_widths is None else set(required_widths)
    if not expected_widths or not expected_widths <= function_widths:
        raise ValueError("Unzulässiger Teilumfang der Browseransichten")
    if not isinstance(views, list) or len(views) != len(expected_widths):
        raise ValueError("Desktop- und Mobilnachweis müssen vollständig vorliegen")
    cases = {case["id"]: case for case in plan["cases"]}
    required_tours = requested_function_tours(plan, page)
    contracts = {entry["id"]: entry for entry in tours or []}
    if set(contracts) != set(required_tours):
        raise ValueError("Rundgangsprüfung benötigt ihre vollständigen aktuellen Originalverträge")
    required_downloads = requested_function_downloads(plan, page)
    download_contracts = {entry["id"]: entry for entry in downloads or []}
    if set(download_contracts) != set(required_downloads):
        raise ValueError("Downloadprüfung benötigt ihre vollständigen aktuellen Originalverträge")
    required_forms = requested_function_forms(plan, page)
    form_contracts = {entry["id"]: entry for entry in forms or []}
    if set(form_contracts) != set(required_forms):
        raise ValueError("Formularprüfung benötigt ihre vollständigen aktuellen Originalverträge")
    required_catalogs = requested_function_catalogs(plan, page)
    catalog_contracts = {entry["id"]: entry for entry in catalogs or []}
    if set(catalog_contracts) != set(required_catalogs):
        raise ValueError("Katalogprüfung benötigt ihre vollständigen aktuellen Originalverträge")
    required_collections = requested_function_collections(plan, page)
    collection_contracts = {entry["id"]: entry for entry in collections or []}
    if set(collection_contracts) != set(required_collections):
        raise ValueError("Standortkartenprüfung benötigt ihre vollständigen aktuellen Originalverträge")
    widths, failures = set(), []
    for view in views:
        fields = {"width", "cases", "checks"} | ({"panoramas"} if required_tours else set())
        fields |= {"downloads"} if required_downloads else set()
        fields |= {"forms"} if required_forms else set()
        fields |= {"catalogs"} if required_catalogs else set()
        fields |= {"collections"} if required_collections else set()
        fields |= {"presentation"} if presentation_paths is not None else set()
        if not isinstance(view, dict) or set(view) != fields or type(view["width"]) is not int:
            raise ValueError("Funktionsnachweis hat keine gültige Ansichtsbreite")
        width, results = view["width"], view["cases"]
        if width not in expected_widths or width in widths or not isinstance(results, list) or len(results) != len(cases):
            raise ValueError("Browseransicht enthält fremde, doppelte oder fehlende Funktionsfälle")
        widths.add(width)
        if view["checks"] != function_view_checks:
            raise ValueError("Seitenaufruf, sichtbare Originalinformationen, Layout und Ressourcen sind nicht vollständig bestätigt")
        if presentation_paths is not None:
            presentation_view(view["presentation"], presentation_paths, attested=require_presentation_review)
        if required_downloads:
            validate_download_view(view["downloads"], download_contracts, attested=require_download_comparison)
        if required_forms:
            validate_form_view(view["forms"], form_contracts, attested=require_form_comparison)
        if required_catalogs:
            validate_catalog_view(view["catalogs"], catalog_contracts)
        if required_collections:
            validate_collection_view(view["collections"], collection_contracts)
        if required_tours:
            panoramas = view["panoramas"]
            if not isinstance(panoramas, list) or len(panoramas) != len(required_tours):
                raise ValueError("Rundgangsnachweis enthält fehlende oder fremde Originalfunktionen")
            identifiers = [entry.get("id") for entry in panoramas if isinstance(entry, dict)]
            if len(identifiers) != len(panoramas) or len(set(identifiers)) != len(identifiers) or set(identifiers) != set(contracts):
                raise ValueError("Rundgangsnachweis enthält doppelte oder ungeklärte Originalfunktionen")
            for panorama in panoramas:
                validate_panorama_structure(panorama, contracts[panorama["id"]], attested=require_image_comparison)
        recorded = set()
        for result in results:
            if not isinstance(result, dict) or not isinstance(result.get("id"), str) or result["id"] not in cases or result["id"] in recorded:
                raise ValueError("Browseransicht enthält keinen eindeutigen eigenen Funktionsfall")
            recorded.add(result["id"])
            checked = function_result(result, cases[result["id"]])
            if checked["status"] != "PASSED":
                failures.append({"width": width, "case": checked["id"], "step": checked["failed_step"], "error": checked["error"]})
    unsupported = [entry["id"] for entry in plan["capabilities"] if entry["status"] == "UNSUPPORTED"]
    complete = inventory.get("capture_complete") is True
    return {
        "status": "PASSED" if complete and not failures and not unsupported else "FAILED",
        "source_sha256": value["source_sha256"],
        "plan_sha256": value["plan_sha256"],
        "capture_complete": complete,
        "failures": failures,
        "unsupported": unsupported,
        "executed_cases": len(cases) * len(widths),
    }
