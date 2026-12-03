import json

from app.website_page_plan_elements import concrete_function_plan, planned_section_layout


def public_mapping_element(element, originals, page_id=None):
    original = originals.get(element["id"], {})
    placements = [place for place in element["placements"] if page_id is None or place["page_id"] == page_id]
    return {
        **{key: element[key] for key in ("id", "necessity", "treatment", "reason", "replacement")},
        "kind": original.get("kind", "Originalelement"),
        "original": json.dumps(original.get("source", element["id"]), ensure_ascii=False),
        "placements": [
            " · ".join(
                [place["page_id"], place["location"], "Darstellungsgröße: " + place["display_size"]]
                + (["Ausschnitt: " + place["crop"]] if place["crop"] else [])
                + (["Verbesserung: " + place["improvement"]] if place["improvement"] else [])
            )
            for place in placements
        ],
    }


def public_page_function(function, plan):
    detail = concrete_function_plan(function["id"], plan)
    return {
        "id": function["id"],
        "kind": function["kind"],
        "original": json.dumps(function["source"], ensure_ascii=False),
        "planned": bool(detail),
        "section_id": detail.get("section_id"),
        "implementation": detail.get("implementation"),
        "interaction": detail.get("interaction"),
        "states": [state["name"] + ": " + state["behavior"] for state in detail.get("states", [])],
    }


def public_planning_page(page, mapping, plans, originals, kind):
    key = page["id"]
    assigned = next((entry for entry in mapping.get("pages", []) if entry["id"] == key), {})
    if not assigned and mapping.get("elements"):
        elements = list(mapping["elements"].values())
        assigned = {
            "elements": [entry for entry in elements if any(place["page_id"] == key for place in entry["placements"])],
            "functions": mapping.get("page_functions", {}).get(key, []),
            "status": "RUNNING",
        }
    saved = plans.get("pages", {}).get(key, {})
    plan = saved.get("plan", {}) if kind == "PAGE_PLANS" else {}
    elements = assigned.get("elements", [])
    status = "COMPLETED" if kind == "DESIGN" else assigned.get("status", "PENDING") if kind == "MAPPING" else saved.get("status", "PENDING")
    if kind == "PAGE_PLANS" and not saved and plans.get("current_page") == key:
        status = "RUNNING" if plans.get("status") == "RUNNING" else "FAILED"
    if kind == "MAPPING" and not mapping.get("pages"):
        started = any(batch.startswith("page:" + key + ":batch:") for batch in mapping.get("completed_batches") or [])
        started = started or mapping.get("assignment_policy") == 2
        status = "RUNNING" if started or mapping.get("current_page") == key else "PENDING"
        if mapping.get("status") == "FAILED" and status == "RUNNING":
            status = "FAILED" if mapping.get("current_page") == key else "INCOMPLETE"
    return {
        "id": key,
        "title": page["title"],
        "path": page.get("path"),
        "purpose": page.get("purpose", "Gemeinsame Gestaltung, Navigation, Komponenten und Zusammenspiel der Seiten"),
        "status": status,
        "elements": [public_mapping_element(entry, originals, key) for entry in elements] if kind == "MAPPING" else [],
        "functions": [public_page_function(function, plan) for function in assigned.get("functions", [])] if kind != "DESIGN" else [],
        "sections": [{**section, "layout": planned_section_layout(plan, section, key)} for section in plan.get("sections", [])],
        "details": [plan[name] for name in ("overview", "shared_components", "desktop", "mobile") if plan.get(name)],
    }
