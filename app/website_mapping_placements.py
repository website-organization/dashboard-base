import json

from app.function_plan_schema import strict_object
from app.website_mapping_policy import mapping_model_options
from app.website_planning_schema import text
from app.website_planning_state import planning_response


def normalize_mapping_placements(progress, context, result, items):
    conflicts = {}
    for element in result["elements"]:
        groups = {}
        for placement in element["placements"]:
            key = (placement["page_id"], placement["location"])
            variants = groups.setdefault(key, [])
            if placement not in variants:
                variants.append(placement)
        element["placements"][:] = [variants[0] for variants in groups.values()]
        for index, variants in enumerate(groups.values()):
            if len(variants) > 1:
                key = str(len(conflicts))
                conflicts[key] = {"element": element, "index": index, "variants": variants}
    if not conflicts:
        return result
    schema = strict_object(
        {
            key: strict_object({"choice": {"type": "integer", "enum": list(range(len(value["variants"])))}, "reason": text})
            for key, value in conflicts.items()
        }
    )
    identifiers = {value["element"]["id"] for value in conflicts.values()}
    decisions = planning_response(
        progress,
        context["phase_rules"] + " Wähle je Konflikt genau eine vorhandene Variante anhand des vollständigen Designs. "
        "Ist das Design nicht eindeutig, wähle die passendste ausführbare Variante und begründe die Entscheidung. "
        "Der Konflikt wird dokumentiert. Fordere keine Entscheidung oder Nachweise vom Admin.",
        schema,
        {
            "design": context["design"],
            "original_elements": [item for item in items if item["id"] in identifiers],
            "conflicts": {key: {"element_id": value["element"]["id"], "variants": value["variants"]} for key, value in conflicts.items()},
        },
        document_input=False,
        **mapping_model_options,
    )
    for key, conflict in conflicts.items():
        decision = decisions[key]
        selected = conflict["variants"][decision["choice"]]
        conflict["element"]["placements"][conflict["index"]] = selected
        conflict["element"]["reason"] += " Zuordnungskonflikt entschieden: " + decision["reason"]
        result.setdefault("findings", []).append(
            {
                "owner": "MAPPING",
                "page_id": selected["page_id"],
                "subject": "Widersprüchliche Einsatzvorgaben entschieden",
                "reason": decision["reason"],
                "next_action": "Die ausgewählte Zuordnung bei der Umsetzung verwenden.",
                "element_ids": [conflict["element"]["id"]],
                "kind": "CONFLICTING_REQUIREMENTS",
                "source_finding_id": None,
                "evidence": json.dumps({"variants": conflict["variants"], "selected": selected}, ensure_ascii=False),
                "missing_evidence": None,
                "status": "DOCUMENTED",
            }
        )
    return result
