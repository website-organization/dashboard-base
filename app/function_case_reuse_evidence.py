from copy import deepcopy

from app.catalog_proof_contract import validate_catalog_view
from app.collection_proof_contract import validate_collection_view
from app.download_proof_contract import validate_download_structure
from app.form_proof_contract import validate_form_structure
from app.media_quality_reuse import rebind_media_quality
from app.panorama_proof_contract import validate_panorama_structure
from app.panorama_rendered_quality import validate_panorama_media

special_families = {
    "tour": ("panoramas", "tours", validate_panorama_structure),
    "download": ("downloads", "downloads", validate_download_structure),
    "form": ("forms", "forms", validate_form_structure),
    "catalog": ("catalogs", "catalogs", validate_catalog_view),
    "locations": ("collections", "collections", validate_collection_view),
}


def reusable_case_evidence(build, execution, page, scenario, view, payload):
    result = {}
    for step in scenario["steps"]:
        if step["kind"] not in special_families:
            continue
        field, family, validate = special_families[step["kind"]]
        contracts = {entry["id"]: entry for entry in payload.get(family, []) if entry["case_id"] == scenario["id"]}
        values = [deepcopy(entry) for entry in view.get(field, []) if entry["case_id"] == scenario["id"]]
        if {entry["id"] for entry in values} != set(contracts) or len(values) != len(contracts):
            raise ValueError("Teilnachweis benötigt sämtliche aktuellen Belege seiner eigenen Spezialfälle")
        if field in {"catalogs", "collections"}:
            validate(values, contracts)
        else:
            for value in values:
                validate(value, contracts[value["id"]], attested=True)
        if field == "panoramas":
            partial = {"width": view["width"], "panoramas": values}
            rebind_media_quality(build, execution["identity"], [partial])
            validate_panorama_media({**build.review, "function_execution": execution}, build.customer_id, page, [partial])
        result[field] = values
    return result


def merge_reused_case_evidence(proof, current, build):
    execution = build.review.get("function_execution", {})
    key = str(current["page_index"])
    saved = execution.get("reused_case_evidence", {}).get(key, {})
    for view in proof["views"]:
        for family, values in saved.get(str(view["width"]), {}).items():
            if not values:
                continue
            existing = {entry["id"] for entry in view.get(family, [])}
            if existing & {entry["id"] for entry in values}:
                raise ValueError("Browser hat einen gespeicherten Spezialnachweis erneut geliefert")
            view.setdefault(family, []).extend(deepcopy(values))
