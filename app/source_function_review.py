import re

from app.build_review_metadata import build_review_metadata
from app.function_inventory import function_inventory
from app.function_planning_state import function_planner_identity
from app.function_result_protocol import validate_function_results
from app.presentation_attestation import validate_presentation_records
from app.presentation_context import presentation_paths
from app.rebuild_plan_validation import validate_completed_rebuild_plan
from app.rebuild_source_projection import planned_original_source
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_plan import function_instructions
from app.source_function_tours import source_function_tours
from app.source_image_information import source_information_ready

source_function_policy = 1


def completed_original_links(review, proof, build_id, publication):
    checks = dict(review.get("checks", {}))
    if any(checks.get(key) == "PENDING" for key in ["original_runtime_links", "original_catalogs", "original_location_maps"]):
        validate_source_function_review(review, proof, build_id, publication)
        for key in ["original_runtime_links", "original_catalogs", "original_location_maps"]:
            if checks.get(key) == "PENDING":
                checks[key] = "PASSED"
    return checks


def validate_source_function_review(review, proof, build_id, publication):
    fields = {"policy", "status", "build_id", "commit", "sequence", "source_tree", "source_sha256", "website_sha256", "planner_sha256", "pages"}
    if not isinstance(proof, dict) or set(proof) != fields or type(proof["policy"]) is not int or proof["policy"] != source_function_policy:
        raise ValueError("Vollständiger automatischer Funktionsnachweis fehlt.")
    if proof["status"] != "PASSED" or type(proof["build_id"]) is not int or proof["build_id"] != build_id:
        raise ValueError("Automatischer Funktionsnachweis ist nicht erfolgreich oder gehört zu einem anderen Build.")
    if not publication or type(proof["sequence"]) is not int:
        raise ValueError("Automatischer Funktionsnachweis ist nicht an eine veröffentlichte Version gebunden.")
    if review.get("rebuild_plan_policy") is not None:
        if type(review["rebuild_plan_policy"]) is not int or review["rebuild_plan_policy"] != 1:
            raise ValueError("Nachbauplanung besitzt keine gültige Prüfversion.")
        validate_completed_rebuild_plan(review, build_id)
    if any(proof[name] != publication.get(name) for name in ["commit", "sequence", "source_tree"]):
        raise ValueError("Automatischer Funktionsnachweis gehört zu einer anderen Veröffentlichung.")
    if proof["source_tree"] != review.get("source_tree") or not re.fullmatch(r"[a-f0-9]{40}", str(proof["source_tree"])):
        raise ValueError("Automatischer Funktionsnachweis gehört nicht zum geprüften Quellbaum.")
    source, planning = planned_original_source(review), review.get("function_planning")
    if not review.get("update_plan") and not source_information_ready(review):
        raise ValueError("Original-Bildinformationen benötigen aktuelle übereinstimmende unabhängige Lesungen.")
    if not isinstance(source, dict) or not isinstance(planning, dict) or planning.get("complete") is not True:
        raise ValueError("Vollständige unabhängige Originalfunktionsplanung fehlt.")
    if type(planning.get("policy")) is not int or planning["policy"] != source_function_policy:
        raise ValueError("Unabhängige Originalfunktionsplanung besitzt keine passende Prüfversion.")
    inventory = function_inventory(review)
    if inventory["capture_complete"] is not True:
        raise ValueError("Originalfunktionen einschließlich eingebetteter Inhalte sind noch nicht vollständig erfasst.")
    planner = function_planner_identity(review, function_instructions)
    expected = {"source_sha256": inventory["source_sha256"], "planner_sha256": planner, "website_sha256": planning.get("website_sha256")}
    if any(planning.get(key) != value or proof.get(key) != value for key, value in expected.items()):
        raise ValueError("Funktionsquelle, Website-Dateien oder unabhängiges Prüfprogramm wurden nach dem Nachweis verändert.")
    if not isinstance(expected["website_sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", expected["website_sha256"]):
        raise ValueError("Eindeutige Prüfsumme der tatsächlich geprüften Website-Dateien fehlt.")
    pages, plans = proof["pages"], planning.get("pages")
    required = {str(page["source_page"]) for page in inventory["pages"]}
    if not isinstance(pages, dict) or not isinstance(plans, dict) or set(pages) != required or set(plans) != required:
        raise ValueError("Automatischer Funktionsnachweis enthält fehlende oder fremde Originalseiten.")
    executed = 0
    for page in inventory["pages"]:
        key = str(page["source_page"])
        checked = validate_function_results(
            pages[key],
            plans[key],
            inventory,
            page,
            tours=source_function_tours(review, plans[key], page),
            downloads=source_function_downloads(review, plans[key], page),
            forms=source_function_forms(review, plans[key], page),
            catalogs=source_function_catalogs(review, plans[key], page, build_id),
            collections=source_function_collections(review, plans[key], page),
            presentation_paths=presentation_paths(review, page),
        )
        if checked["status"] != "PASSED":
            raise ValueError("Originalfunktion ist fehlgeschlagen oder noch ungeklärt: " + page["path"])
        validate_presentation_records(build_id, review, page, pages[key]["views"])
        executed += checked["executed_cases"]
    return {"status": "PASSED", "pages": len(required), "executed_cases": executed}


def source_function_review_error(build, publication):
    review = build_review_metadata(build)
    if review.get("independent_website"):
        from app.website_project_gate import project_workflow_error

        return project_workflow_error(review)
    if build.update_request_id:
        return None
    if review.get("source") and review.get("rebuild_plan_policy") is None:
        return "Automatische Originalfunktionsprüfung ist noch nicht bestanden. Vollständiger aktueller Nachbauplan fehlt."
    if "source_function_policy" not in review:
        return None
    try:
        if type(review["source_function_policy"]) is not int or review["source_function_policy"] != source_function_policy:
            raise ValueError("Automatische Originalfunktionsprüfung hat keine gültige Prüfversion.")
        validate_source_function_review(review, review.get("source_functions"), build.id, publication)
        if any(page.get("catalog_states") for page in review["source"]["pages"]) and review.get("checks", {}).get("original_catalogs") != "PASSED":
            raise ValueError("Nachgeladene Originalkataloge benötigen noch ihre vollständige aktuelle Zustandsprüfung.")
        if (
            any(page.get("embedded_maps") for page in review["source"]["pages"])
            and review.get("checks", {}).get("original_location_maps") != "PASSED"
        ):
            raise ValueError("Original-Standortkarten benötigen noch ihre vollständige aktuelle Browserprüfung.")
        if review.get("checks", {}).get("original_runtime_links") not in {None, "NOT_REQUIRED", "PASSED"}:
            raise ValueError("Dynamische Originalverweise besitzen noch keinen abgeschlossenen Browsernachweis.")
    except (ValueError, TypeError, KeyError) as error:
        return "Automatische Originalfunktionsprüfung ist noch nicht bestanden. " + str(error)
    return None
