from collections import Counter

from app.function_plan_schema import strict_object
from app.website_browser_plan_repair import assess_browser_plan
from app.website_inspection_sampling import inspection_instructions_context
from app.website_inspection_trace import inspection_update
from app.website_planning_validation import validate_schema


def select_browser_pages(context, targets, workspace, inherited):
    identifiers = [target["page"]["id"] for target in targets]
    if not identifiers or len(set(identifiers)) != len(identifiers):
        raise ValueError("Vorschau-Stichprobe benötigt eindeutige verfügbare Zielseiten")
    inventory = workspace.inventory()
    pages = [
        {
            "page": target["page"],
            "element_count": len(target["mapping"]["elements"]),
            "function_kinds": dict(Counter(function["kind"] for function in target["functions"])),
            "implemented": "src/pages/" + target["page"]["id"] + "/main.tsx" in inventory,
        }
        for target in targets
    ]
    schema = strict_object(
        {
            "page_ids": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"type": "string", "enum": identifiers}},
            "selection_reason": {"type": "string", "minLength": 1},
        }
    )
    prompt = {
        "inspection_stage": "PLAN",
        "area": "Seitenauswahl für die Vorschauprüfung",
        "instructions": (
            "Wähle anhand dieser kompakten Seitenübersicht selbst eine kleine sinnvolle Stichprobe für die Vorschauprüfung. "
            "Berücksichtige unterschiedliche Besucheraufgaben und vorhandene Funktionen sowie aktuelle Änderungsanweisungen. "
            "Wähle passende umgesetzte Seiten. Wenn Seitenwechsel geprüft werden sollen, wähle auch ihre benötigten Zielseiten. "
            "Gib ausschließlich page_ids und selection_reason zurück. Die Auswahl verlangt keine vollständige Websiteabdeckung. "
            "Detaildaten und Code der ausgewählten Seiten werden anschließend zur Planung konkreter Playwright-Fälle geladen. "
            "Erstelle jetzt keine Prüfschritte und bewerte keine Websitefehler."
        ),
        "context": inspection_instructions_context(context, (2,)),
        "pages": pages,
        "inherited": [{key: entry.get(key) for key in ("id", "page_id", "path", "owner", "subject")} for entry in inherited],
    }

    def validate(result):
        validate_schema(result, schema)
        selected = set(result["page_ids"])
        if len(selected) != len(result["page_ids"]):
            raise ValueError("Seitenauswahl darf keine doppelten Kennungen enthalten")
        return [target for target in targets if target["page"]["id"] in selected], result["selection_reason"]

    selected, reason = assess_browser_plan(prompt, schema, validate)
    inspection_update(selected_page_ids=[target["page"]["id"] for target in selected], selection_reason=reason)
    return selected, reason


def selected_browser_design(design, targets):
    identifiers = {target["page"]["id"] for target in targets}
    result = {**design, "pages": [page for page in design["pages"] if page["id"] in identifiers]}
    for key in ("improvements", "image_positions"):
        result[key] = [entry for entry in design.get(key, []) if not entry.get("page_ids") or identifiers.intersection(entry["page_ids"])]
    result["findings"] = [entry for entry in design.get("findings", []) if entry.get("page_id") is None or entry["page_id"] in identifiers]
    return result
