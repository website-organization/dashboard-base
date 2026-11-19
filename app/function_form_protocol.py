import re


def validate_form_step(value):
    if not isinstance(value, str) or not re.fullmatch(r"p[0-9]{1,3}:form[0-9]{1,3}", value):
        raise ValueError("Formularprüfung benötigt ihre eigene erfasste Originalfunktion")


def requested_function_forms(plan, page):
    available = {entry["id"]: entry.get("source", {}) for entry in page["capabilities"] if entry["kind"] == "FORM"}
    selected = {}
    for case in plan["cases"]:
        for step in case["steps"]:
            if step["kind"] != "form":
                continue
            identifier = step["value"]
            if identifier not in available or identifier in selected:
                raise ValueError("Formularprüfung benötigt genau einen zugeordneten eigenen Browserablauf")
            selected[identifier] = {"case_id": case["id"], "source": available[identifier]}
    for capability in plan["capabilities"]:
        identifier = capability["id"]
        source = available.get(identifier, {})
        required = source.get("method") == "post" and source.get("action", "").startswith(("https://", "http://"))
        if (
            capability["status"] == "CASES_REQUIRED"
            and required
            and (identifier not in selected or selected[identifier]["case_id"] not in capability["case_ids"])
        ):
            raise ValueError("Originalformular benötigt einen tatsächlichen Eingabe- und Übermittlungsnachweis")
    return selected
