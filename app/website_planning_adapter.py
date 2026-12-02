from collections import Counter

from app.website_page_plan_elements import planned_section_layout


def bound_element_action(element):
    implementation = " · ".join(
        f"{place['page_id']}: {place['location']}; Größe: {place['display_size']}; "
        f"Ausschnitt: {place['crop'] or 'vollständig'}; Verbesserung: {place['improvement'] or 'keine'}"
        for place in element["placements"]
    )
    if element["replacement"]:
        implementation += " Ersatz: " + element["replacement"]
    return {
        "action": {"PRESERVE": "PRESERVE", "IMPROVE": "REVISE", "REPLACE": "REPLACE", "DISCARD": "OMIT"}[element["treatment"]],
        "reason": element["reason"],
        "implementation": implementation or "Begründet verworfen: " + element["reason"],
        "acceptance": ["Verbindliches Mapping und Seitenplan prüfen: " + element["id"]],
    }


def bound_function_plan(function, contract):
    descriptions = []
    methods = set()
    for page_id, page in contract["page_plans"].items():
        for entry in page["plan"]["functions"]:
            if entry["id"] == function["id"]:
                methods.add(entry["method"])
                states = "; ".join(state["name"] + ": " + state["behavior"] for state in entry["states"])
                descriptions.append(
                    f"{page_id} / {entry['section_id']}: {entry['implementation']} · Bedienung: {entry['interaction']} · Zustände: {states}"
                )
    return {
        "id": function["id"],
        "method": next(iter(methods)) if len(methods) == 1 else "STATIC_NATIVE" if descriptions else "UNRESOLVED",
        "reason": "Aus dem verbindlichen Seitenplan übernommen" if descriptions else "Konkrete Funktionsplanung ist noch offen",
        "implementation": "\n".join(descriptions) or "In der nächsten Schleife anhand des dokumentierten Befunds konkret planen.",
        "acceptance": ["Bedienverhalten und sämtliche im Seitenplan beschriebenen Zustände auf Desktop und Mobil prüfen"],
    }


def bound_rebuild_plan(context):
    contract = context["website_planning_contract"]
    design, elements = contract["design"], contract["elements"]
    groups, overrides = [], []
    for group in context["groups"]:
        decisions = {item["id"]: bound_element_action(elements[item["id"]]) for item in group["items"]}
        common = Counter(entry["action"] for entry in decisions.values()).most_common(1)[0][0]
        default = next(entry for entry in decisions.values() if entry["action"] == common)
        groups.append({"kind": group["kind"], **default})
        overrides.extend({"id": key, **entry} for key, entry in decisions.items() if entry != default or entry["action"] == "OMIT")
    blockers = [
        {"subject": finding["subject"], "reason": finding["reason"], "next_action": finding["next_action"]}
        for page in contract["page_plans"].values()
        for finding in page["plan"]["findings"]
    ]
    layouts = [
        page_id + " / " + section["id"] + ": " + planned_section_layout(page["plan"], section, page_id)
        for page_id, page in contract["page_plans"].items()
        for section in page["plan"]["sections"]
    ]
    return {
        "page_index": context["page_index"],
        "overview": design["overall_effect"],
        "layout": "\n".join([design["visual_hierarchy"], design["navigation"], design["desktop"], design["mobile"], *layouts]),
        "improvements": [design[key] for key in ("typography", "colors", "spacing", "content_widths", "imagery", "recurring_elements")],
        "groups": groups,
        "overrides": overrides,
        "capabilities": [bound_function_plan(function, contract) for function in context["capabilities"]],
        "findings": [
            {
                "id": item["id"],
                "resolution": elements[item["id"]]["original_finding_resolution"],
                "reason": elements[item["id"]]["reason"],
                "evidence": [item["id"]],
            }
            for group in context["groups"]
            for item in group["items"]
            if item["kind"] == "FINDING"
        ],
        "blockers": blockers,
    }
