from copy import deepcopy


def bind_page_elements(plan, page):
    sections = {section["id"]: section for section in plan["sections"]}
    assigned = {element["id"]: element for element in page["elements"]}
    entries = {entry["id"]: entry for entry in plan["element_plans"]}
    if len(entries) != len(plan["element_plans"]) or entries.keys() != assigned.keys():
        raise ValueError("Seitenplan benötigt die konkrete Umsetzung jedes zugeordneten Originalelements genau einmal")
    for key, entry in entries.items():
        if entry["section_id"] not in sections or key not in sections[entry["section_id"]]["element_ids"]:
            raise ValueError("Originalelement benötigt einen Verweis auf seinen tatsächlichen Bereich im Seitenplan")
        entry["assignment"] = deepcopy(assigned[key])
    for function in plan["functions"]:
        original = next(value for value in page["functions"] if value["id"] == function["id"])
        targets = set(sections[function["section_id"]]["element_ids"])
        if not targets.intersection(original["original_positions"]):
            raise ValueError("Funktion und ihre Originalelemente müssen demselben konkreten Seitenbereich zugeordnet sein")
        if function["method"] == "SHARED_CATALOG" and not original["source"].get("catalog_state"):
            raise ValueError("Katalogkomponente darf nur für eine tatsächlich erfasste Katalogfunktion eingeplant werden")
        if function["method"] == "SHARED_LOCATION_COLLECTION" and not original["source"].get("original_map"):
            raise ValueError("Kartenkomponente benötigt die tatsächliche Originalkarte dieser Funktion")
        if function["method"] == "SHARED_PANORAMA" and original["kind"] != "PANORAMA":
            raise ValueError("Panoramakomponente benötigt einen tatsächlich erfassten Rundgang")
        if function["method"] == "OWN_FORM_BACKEND" and original["kind"] != "FORM":
            raise ValueError("Formularverarbeitung darf nur für ein tatsächlich erfasstes Formular eingeplant werden")
    return plan


def planned_section_layout(plan, section, page_id):
    values = [section["layout"]]
    for entry in plan.get("element_plans", []):
        if entry["section_id"] != section["id"]:
            continue
        values.append(entry["id"] + ": " + entry["implementation"])
        values.extend(["Desktop: " + entry["desktop"], "Mobil: " + entry["mobile"]])
        assignment = entry["assignment"]
        values.append("Begründung: " + assignment["reason"])
        if assignment["replacement"]:
            values.append("Gleichwertige Ersatzlösung: " + assignment["replacement"])
        for place in assignment["placements"]:
            if place["page_id"] != page_id:
                continue
            values.extend(["Einsatzort: " + place["location"], "Darstellungsgröße: " + place["display_size"]])
            if place["crop"]:
                values.append("Ausschnitt: " + place["crop"])
            if place["improvement"]:
                values.append("Verbesserungsmaßnahme: " + place["improvement"])
    return "\n".join(values)


def concrete_function_plan(function_id, plan):
    entries = [entry for entry in plan.get("functions", []) if entry.get("id") == function_id]
    if len(entries) != 1:
        return {}
    entry = entries[0]
    if not any(section.get("id") == entry.get("section_id") for section in plan.get("sections", [])):
        return {}
    if not all(isinstance(entry.get(key), str) and entry[key].strip() for key in ("implementation", "interaction", "method")):
        return {}
    states = entry.get("states")
    if not isinstance(states, list) or not states:
        return {}
    for state in states:
        if not isinstance(state, dict) or not all(isinstance(state.get(key), str) and state[key].strip() for key in ("name", "behavior")):
            return {}
    return entry
