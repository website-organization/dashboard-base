from app.agent_assessment import assess_source_functions
from app.function_plan_schema import strict_object
from app.function_rebuild_plan import function_rebuild_plan
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes
from app.website_planned_ownership import planned_page_ownership


def prepare_page_ownership(progress):
    review = progress.state
    source = planned_original_source(review)
    routes = page_routes(source)
    canonical = set(routes.values())
    fixed = planned_page_ownership(review)
    extras = [
        entry
        for entry in review.get("response", {}).get("files", [])
        if entry["path"].endswith(".html") and entry["path"] not in canonical and entry["path"] not in fixed
    ]
    paths = {entry["path"] for entry in extras}
    originals = [{"source_page": index, "path": routes[page["url"]], "original": page} for index, page in enumerate(source["pages"])]
    plans = {}
    if extras:
        for index in range(len(originals)):
            try:
                plans[str(index)] = function_rebuild_plan(review, index)
            except (ValueError, KeyError, TypeError, OSError) as error:
                plans[str(index)] = {"unavailable": str(error)[:2000]}
    identity = inventory_digest({"originals": originals, "plans": plans, "additional_pages": extras, "mapped_pages": fixed})
    prior = review.get("generated_page_ownership", {})
    if prior.get("identity") == identity:
        return prior

    def entry_identity(entry, owners):
        return inventory_digest(
            {
                "page": entry,
                "originals": [originals[index] for index in owners],
                "plans": {str(index): plans[str(index)] for index in owners},
            }
        )

    entries, pending = [], []
    for entry in extras:
        saved = prior.get("pages", {}).get(entry["path"], {})
        owners = saved.get("source_pages", [])
        valid = owners and all(type(index) is int and 0 <= index < len(originals) for index in owners)
        if valid and saved.get("input_sha256") == entry_identity(entry, owners):
            entries.append(saved)
        else:
            pending.append(entry)
    if pending:
        paths = {entry["path"] for entry in pending}
        schema = strict_object(
            {
                "pages": {
                    "type": "array",
                    "minItems": len(paths),
                    "maxItems": len(paths),
                    "items": strict_object(
                        {
                            "path": {"type": "string", "enum": sorted(paths)},
                            "source_pages": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": len(originals),
                                "items": {"type": "integer", "minimum": 0, "maximum": len(originals) - 1},
                            },
                            "reason": {"type": "string", "minLength": 1},
                        }
                    ),
                }
            }
        )
        result = assess_source_functions(
            {
                "instructions": "Ordne jede zusätzliche erzeugte HTML-Seite anhand der Originalinhalte und konkreten Nachbauentscheidungen "
                "allen fachlich zugehörigen Originalseiten zu. Begründe die Herkunft. Keine Zuordnung nur anhand des Dateinamens "
                "und keine beliebige erste Originalseite wählen. Plane vollständige Inhalts- und Funktionsprüfungen ihrer Besucheraufgaben.",
                "originals": originals,
                "plans": plans,
                "additional_pages": pending,
            },
            schema,
        )
        proposed = result["pages"]
        if {entry["path"] for entry in proposed} != paths or len(proposed) != len(paths):
            raise ValueError("Zusätzliche Seiten benötigen eine vollständige eindeutige Herkunftszuordnung")
        for entry in proposed:
            if not entry["source_pages"] or any(type(index) is not int or not 0 <= index < len(originals) for index in entry["source_pages"]):
                raise ValueError("Zusätzliche Seite verweist auf eine fremde Originalseite")
            own = next(value for value in pending if value["path"] == entry["path"])
            entry["input_sha256"] = entry_identity(own, entry["source_pages"])
            entries.append(entry)
    record = {"identity": identity, "pages": {**{entry["path"]: entry for entry in entries}, **fixed}}
    progress.save("FUNCTION_PAGE_OWNERSHIP", generated_page_ownership=record)
    return record
