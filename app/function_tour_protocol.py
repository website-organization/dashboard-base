import re


def requested_function_tours(plan, page):
    available = {entry["id"]: entry["source"] for entry in page["capabilities"] if entry["kind"] == "PANORAMA"}
    selected = {}
    for case in plan["cases"]:
        kinds = {step["kind"] for step in case["steps"]}
        if {"tour", "resize"} <= kinds:
            raise ValueError("Vollständige Rundgangsprüfung und Größenwechsel benötigen getrennte Fälle mit eigener Ausgangsprüfung")
        for step in case["steps"]:
            if step["kind"] != "tour":
                continue
            identifier = step["value"]
            if identifier not in available or identifier in selected:
                raise ValueError("Rundgangsnachweis benötigt genau einen eigenen vollständigen Browserablauf")
            selected[identifier] = {"case_id": case["id"], "source": available[identifier]}
    for capability in plan["capabilities"]:
        identifier = capability["id"]
        if (
            identifier in available
            and capability["status"] == "CASES_REQUIRED"
            and (identifier not in selected or selected[identifier]["case_id"] not in capability["case_ids"])
        ):
            raise ValueError("Originalrundgang benötigt seine vollständige Bedien- und Bildprüfung")
    return selected


def validate_tour_step(value):
    if not re.fullmatch(r"p[0-9]{1,3}:panorama[0-9]{1,3}", value):
        raise ValueError("Browser-Rundgangsschritt benötigt eine erfasste Originalfunktion")
