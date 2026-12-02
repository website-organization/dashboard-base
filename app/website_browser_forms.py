from copy import deepcopy

from app.source_function_forms import approved_form_fields, approved_function_form_backend
from app.source_function_inventory import inventory_digest


def browser_form_materials(context, target):
    capture = context["results"].get("0", {}).get("data", {})
    selected = {function["id"] for function in target["plan"]["functions"]}
    forms = [
        function
        for function in capture.get("functions", [])
        if function["id"] in selected and function["kind"] == "FORM" and function.get("source", {}).get("method", "").lower() == "post"
    ]
    if not forms:
        return {}
    review = {**capture.get("state", {}), "source": capture["source"]}
    backend = approved_function_form_backend(review)
    if backend is None:
        raise ValueError("Zugeordnete POST-Formulare benötigen ihren freigegebenen eigenen Formularserver")
    return {entry["id"]: {"id": entry["id"], **approved_form_fields(review, backend, entry["source"])} for entry in forms}


def bind_browser_forms(program, available):
    contracts, covered = [], set()
    for case in program["cases"]:
        for step in case["steps"]:
            if step["kind"] != "form":
                continue
            identifier = step["value"]
            if identifier not in available or identifier in covered:
                raise ValueError("Formularprüfung benötigt einen eindeutigen aktuellen Originalvertrag und Browserfall")
            covered.add(identifier)
            contract = {**deepcopy(available[identifier]), "case_id": case["id"]}
            contracts.append({**contract, "contract_sha256": inventory_digest(contract)})
    if covered != set(available):
        raise ValueError("Alle zugeordneten POST-Formulare benötigen eine tatsächliche signierte Serverprüfung")
    program["forms"] = contracts
    return program
