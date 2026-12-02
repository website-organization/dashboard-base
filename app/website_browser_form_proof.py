from copy import deepcopy

from app.form_proof_contract import validate_form_structure
from app.form_received import attest_form_results


def inspect_form_receipt(view, program, passed):
    cases = {case["id"] for case in program["cases"] if view["width"] in case["widths"]}
    contracts = {entry["id"]: entry for entry in program.get("forms", []) if entry["case_id"] in cases}
    forms = view.get("forms", [])
    if not isinstance(forms, list):
        raise ValueError("Formularnachweise der aktuellen Browseransicht fehlen")
    recorded = set()
    for entry in forms:
        if not isinstance(entry, dict) or entry.get("id") not in contracts or entry["id"] in recorded:
            raise ValueError("Formular gehört nicht eindeutig zum aktuellen Seitenplan und Browserfall")
        recorded.add(entry["id"])
        validate_form_structure(entry, contracts[entry["id"]], attested=False)
    if passed and recorded != set(contracts):
        raise ValueError("Erfolgreiche Vorschauprüfung benötigt jeden tatsächlichen Originalformularnachweis")


def attest_browser_forms(page, task, checked):
    contracts = page["program"].get("forms", [])
    if not contracts:
        return
    proof = page["proof"]
    skipped = {
        str(view["width"]): [
            {"id": contract["case_id"]} for contract in contracts if contract["id"] not in {entry["id"] for entry in view.get("forms", [])}
        ]
        for view in proof["views"]
    }
    publication = {"build_id": proof["build_id"], "round": proof["round"], "mode": "LIVE"}
    attest_form_results(deepcopy(proof), task, contracts, {}, checked, skipped, publication=publication)
