from app.website_planning_instructions import mapping_instructions
from app.website_planning_schema import route_mapping_schema
from app.website_planning_state import planning_response, record_planning_findings, save_stage
from app.website_planning_validation import indexed_records


def mapping_page_sources(page, elements, catalogue):
    originals = {item["id"]: item for item in catalogue["items"]}
    identifiers = [key for key, element in elements.items() if any(place["page_id"] == page["id"] for place in element["placements"])]
    return sorted({origin["page"] for key in identifiers for origin in originals[key]["origins"] if origin["page"] is not None})


def map_original_routes(progress, stage, context, elements, catalogue):
    routes = dict(stage["data"].get("routes", {}))
    corrections = list(stage["data"].get("corrections", []))
    pages = [{**page, "source_pages": mapping_page_sources(page, elements, catalogue)} for page in context["design"]["pages"]]
    source = context["source"]["pages"]
    for start in range(0, len(source), 64):
        indices = [str(index) for index in range(start, min(start + 64, len(source))) if str(index) not in routes]
        if not indices:
            continue
        schema = route_mapping_schema(indices, [page["id"] for page in pages])
        instructions = mapping_instructions + (
            " Ordne jetzt jede beauftragte Originalseiten-URL genau einer primären Zielseite zu. Diese technische Linkzuordnung "
            "ändert keine Inhaltsentscheidung. Wähle eine Zielseite mit tatsächlich zugeordneten Originalelementen der jeweiligen "
            "Originalseite. Bei vollständig begründet verworfenen leeren Originalseiten wähle eine sinnvolle vorhandene "
            "Orientierungsseite. Erhalte sämtliche Sprachversionen und die Zuordnung ihrer Sprachwechsel."
        )
        result = planning_response(
            progress,
            instructions,
            schema,
            {**context, "target_pages": pages, "original_routes": {key: source[int(key)] for key in indices}, "elements": elements},
        )
        proposed = indexed_records(result["routes"])
        if set(proposed) != set(indices):
            raise ValueError("Mapping benötigt für jede Originalseiten-URL eine eindeutige primäre Zielseite")
        for key, entry in proposed.items():
            candidates = [page["id"] for page in pages if int(key) in page["source_pages"]]
            if candidates and entry["page_id"] not in candidates:
                raise ValueError("Primäre Zielseite widerspricht der tatsächlichen Inhaltszuordnung")
        routes.update(proposed)
        corrections.extend(result["corrections"])
        record_planning_findings(progress, "MAPPING", result["findings"])
        stage = save_stage(progress, "MAPPING", stage, data={**stage["data"], "routes": routes, "corrections": corrections})
    return stage, routes
