from copy import deepcopy

from app.rebuild_delta_projection import compact_previous_blockers, compact_previous_findings
from app.rebuild_plan_bound_schema import bound_rebuild_plan_schema
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_plan_storage import validated_rebuild_record
from app.rebuild_word_history import has_new_review_evidence
from app.source_function_inventory import inventory_digest

replacement_fields = {"groups": "kind", "overrides": "id", "capabilities": "id", "findings": "id"}
nullable_fields = {"overview", "layout", "improvements", "blockers"}


def previous_plan_prompt(previous, context):
    request = {key: value for key, value in previous.items() if key != "previous_attempts"}
    positions = {entry["id"]: entry for group in context["groups"] for entry in group["items"]}
    bindings = {"overridden_positions": "overrides", "source_findings": "findings"}
    for name, decisions in bindings.items():
        expected = {item["id"]: positions[item["id"]] for item in previous["plan"][decisions]}
        if request.get(name) != expected:
            raise ValueError("Vorgängerplan enthält abweichende Originalpositionen")
        request.pop(name)
    request["position_bindings"] = (
        "overridden_positions und source_findings sind über die IDs in plan.overrides bzw. plan.findings vollständig bestimmt. "
        "Zu jeder ID gehört der vollständige gleichnamige Eintrag in original.groups[].items[] einschließlich Herkunft und Originalinhalt. "
        "Löse die dort angegebenen Tabellen- und Quellenverweise auf. Alle ursprünglichen Befunde und Entscheidungen bleiben zu prüfen."
    )
    return compact_previous_findings(compact_previous_blockers(request, context["groups"]), context["groups"])


def validate_delta_source(context, previous):
    if not isinstance(previous, dict) or previous.get("status") != "BLOCKED":
        raise ValueError("Planänderung benötigt genau den unveränderten ersten gesperrten Versuch")
    if previous.get("previous_attempts") and not has_new_review_evidence(previous, context):
        raise ValueError("Weitere Planänderung benötigt einen neuen unabhängigen Prüfbefund")
    if previous.get("input_sha256") != inventory_digest(context) or validated_rebuild_record(previous, context) != previous:
        raise ValueError("Planänderung gehört nicht zum eigenen unveränderten Originalbereich")


def rebuild_delta_schema(context, previous):
    validate_delta_source(context, previous)
    properties = bound_rebuild_plan_schema(context)["properties"]
    changes = {name: {"anyOf": [properties[name], {"type": "null"}]} for name in sorted(nullable_fields)}
    for name in replacement_fields:
        changes[name] = {**properties[name], "minItems": 0}
    removed = [entry["id"] for entry in previous["plan"]["overrides"]]
    changes["remove_overrides"] = {
        "type": "array",
        "minItems": 0,
        "maxItems": len(removed),
        "items": {"type": "string", **({"enum": removed} if removed else {})},
    }
    return {"type": "object", "properties": changes, "required": sorted(changes), "additionalProperties": False}


def apply_rebuild_delta(context, previous, delta):
    validate_delta_source(context, previous)
    expected = set(replacement_fields) | nullable_fields | {"remove_overrides"}
    if not isinstance(delta, dict) or set(delta) != expected:
        raise ValueError("Planänderung besitzt keinen vollständigen begrenzten Änderungsvertrag")
    plan = deepcopy(previous["plan"])
    removed = delta["remove_overrides"]
    original_overrides = {entry["id"] for entry in plan["overrides"]}
    if not isinstance(removed, list) or any(not isinstance(value, str) for value in removed):
        raise ValueError("Planänderung enthält keine eindeutigen eigenen Einzelentscheidungen")
    if len(set(removed)) != len(removed) or not set(removed) <= original_overrides:
        raise ValueError("Planänderung entfernt fremde oder doppelte Einzelentscheidungen")
    for name in nullable_fields:
        if delta[name] is not None:
            plan[name] = deepcopy(delta[name])
    for name, key in replacement_fields.items():
        values = delta[name]
        if not isinstance(values, list) or any(not isinstance(entry, dict) or not isinstance(entry.get(key), str) for entry in values):
            raise ValueError("Planänderung enthält keine eindeutigen vollständigen Entscheidungsänderungen")
        replacements = {entry[key]: entry for entry in values}
        if len(replacements) != len(values):
            raise ValueError("Planänderung enthält widersprüchliche doppelte Entscheidungsänderungen")
        if name == "overrides" and set(replacements) & set(removed):
            raise ValueError("Planänderung entfernt und ersetzt dieselbe Einzelentscheidung")
        if name != "overrides" and not set(replacements) <= {entry[key] for entry in plan[name]}:
            raise ValueError("Planänderung enthält eine fremde Pflichtentscheidung")
        merged = []
        for entry in plan[name]:
            if name == "overrides" and entry[key] in removed:
                continue
            merged.append(deepcopy(replacements.pop(entry[key], entry)))
        plan[name] = [*merged, *deepcopy(list(replacements.values()))]
    return validate_rebuild_plan(plan, context)["plan"]


delta_instructions = (
    "Gib ausschließlich die notwendigen Änderungen am vorherigen Nachbauplan im Änderungs-Schema zurück. "
    "Beschränke jede Ersetzung auf die konkret beanstandeten Angaben; übernimm nicht beanstandete Textstellen wortgetreu. "
    "Ergänze bei einer Bildtextkorrektur keine weiteren, im Befund nicht verlangten Beschriftungen oder Bestätigungsbehauptungen. "
    "Unlesbare Hintergrundfragmente bleiben ohne ergänzten Wortlaut in den erhaltenen Originalpixeln. "
    "Unveränderte overview,layout,improvements,blockers sind null; unveränderte Entscheidungslisten sind []. "
    "groups,overrides,capabilities,findings enthalten nur vollständig ersetzte oder neue eigene Entscheidungen. "
    "Neue Einträge sind ausschließlich bei overrides zulässig und müssen echte Originalpositionen benennen. "
    "remove_overrides nennt nur ausdrücklich entfallende bisherige Einzelentscheidungen; Pflichtentscheidungen bleiben erhalten. "
    "Der vollständige Plan wird nativ aus dem unveränderten früheren Vorschlag und diesen Änderungen gebildet, "
    "vollständig validiert und anschließend erneut unabhängig geprüft. Keine Freigabe übertragen oder negative Befunde ausblenden."
)
