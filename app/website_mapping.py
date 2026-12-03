from app.assessment_context import phase_assessments
from app.original_catalogue_storage import load_original_catalogue
from app.pipeline_failure_types import round_failures
from app.source_function_inventory import inventory_digest
from app.website_mapping_derivations import mapping_functions
from app.website_mapping_evidence import mapping_evidence
from app.website_mapping_findings import mapping_finding_instructions, normalize_mapping_findings
from app.website_mapping_functions import original_mapping_functions
from app.website_mapping_parallel import assign_mapping_batches
from app.website_mapping_policy import mapping_batch_size, mapping_model_options
from app.website_mapping_response import mapping_batch_schema, mapping_response_diagnostic
from app.website_mapping_routes import mapping_page_sources, mapping_routes
from app.website_planning_instructions import mapping_instructions
from app.website_planning_materials import planning_materials
from app.website_planning_state import (
    begin_stage,
    finish_stage,
    planning_corrections,
    planning_response,
    require_stage,
    save_stage,
)
from app.website_planning_validation import validate_mapping


def map_original_batch(progress, context, items):
    if not 1 <= len(items) <= mapping_batch_size:
        raise ValueError(f"Ein Mappingaufruf benötigt zwischen 1 und {mapping_batch_size} Katalogeinträgen")
    page_ids = [entry["id"] for entry in context["design"]["pages"]]
    captured = {}

    def remember(raw):
        captured["raw_response"] = raw

    try:
        with phase_assessments(None):
            result = planning_response(
                progress,
                mapping_instructions
                + mapping_finding_instructions
                + (
                    " Bewerte jede beauftragte Originalposition genau einmal für sämtliche vorgesehenen Zielseiten gemeinsam. "
                    "Ordne sie unmittelbar allen tatsächlich passenden Zielseiten in placements zu oder verwerfe sie begründet. "
                    "Gemeinsam genutzte Inhalte benötigen mehrere placements derselben Entscheidung, keine erneute Bewertung je Seite. "
                    "Die vollständige Liste unter design.pages ist verbindlich; erfinde keine Zielseiten. "
                    "elements ist ein Objekt: Jede beauftragte Katalogkennung ist ein verpflichtendes Feld mit genau einer Entscheidung. "
                    "Füge innerhalb der Entscheidung kein weiteres id-Feld hinzu. Lasse keine Kennung aus, auch bei Unklarheiten. "
                    "Begründe Weglassen ausdrücklich mit DISCARD; dokumentiere Unklarheiten unter reason und findings. "
                    "DISCARD verlangt UNNECESSARY und leere placements; alle anderen Behandlungen verlangen mindestens einen Einsatzort. "
                    "original_finding_resolution muss nur für FINDING gesetzt sein und bei allen anderen Katalogtypen null bleiben. "
                    "Verwende ausschließlich den vollständigen Designplan und die beigefügten Originalpositionen samt ihrer Herkunftsbelege. "
                    "Frühere Ergebnisse werden nicht zusätzlich herangezogen; corrections bleibt in diesem Zuordnungsaufruf leer."
                ),
                mapping_batch_schema(items, page_ids, context["design"].get("findings", [])),
                {"design": context["design"], "original_elements": items},
                response_observer=remember,
                document_input=False,
                **mapping_model_options,
            )
        result = {**result, "elements": [{"id": key, **entry} for key, entry in result["elements"].items()]}
        validate_mapping(result, items)
        return normalize_mapping_findings(result, items, context["design"])
    except round_failures as error:
        diagnostic = mapping_response_diagnostic(captured.get("raw_response"), [item["id"] for item in items], error)
        error.mapping_diagnostic = diagnostic
        error.validation_errors = diagnostic["errors"]
        raise


def prepare_website_mapping(progress):
    design = require_stage(progress, "DESIGN")
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    functions = original_mapping_functions(progress.state["source"], catalogue)
    context = {
        "design": design,
        "source": progress.state["source"],
        "capture": {key: value for key, value in progress.state.items() if key.startswith("original_")},
        "functions": functions,
        "documented_original_failures": [
            entry for entry in getattr(progress, "context", {}).get("results", {}).get("0", {}).get("findings", []) if entry["status"] == "DOCUMENTED"
        ],
        "materials": planning_materials(progress.state),
        "original_image_information": progress.state.get("original_image_information"),
        "previous_findings": planning_corrections(progress.state, "MAPPING"),
    }
    stage = begin_stage(progress, "MAPPING", {**context, "catalogue": catalogue})
    if stage["status"] == "COMPLETED":
        return stage
    if stage.get("assignment_policy") != 2 or stage.get("finding_policy") != 1 or stage.get("batch_size", 64) != mapping_batch_size:
        number = progress.state["pipeline"]["round"]
        progress.save(
            "WEBSITE_PLANNING_FINDINGS",
            website_planning_findings=[
                entry
                for entry in progress.state.get("website_planning_findings", [])
                if entry["round"] != number or entry["reported_by"] != "MAPPING"
            ],
            round_findings=[
                entry
                for entry in progress.state.get("round_findings", [])
                if entry["phase"] != 6 or not entry["action"].startswith("planning_finding_")
            ],
        )
        stage = save_stage(
            progress,
            "MAPPING",
            stage,
            assignment_policy=2,
            finding_policy=1,
            batch_size=mapping_batch_size,
            completed_batches=[],
            batch_failures={},
            function_batches=[],
            current_page=None,
            data={"elements": {}, "functions": functions, "corrections": [], "routes": {}},
        )
    stage = save_stage(progress, "MAPPING", stage, catalogue_sha256=inventory_digest(catalogue), element_total=len(catalogue["items"]))
    enriched = {**catalogue, "items": mapping_evidence(progress, catalogue)}
    stage, known = assign_mapping_batches(progress, stage, context, enriched, map_original_batch)
    elements = list(known.values())
    validate_mapping({"elements": elements}, catalogue["items"])
    routes = mapping_routes(context["source"]["pages"], design["pages"], known, catalogue)
    page_functions, dispositions = mapping_functions(functions, known, [page["id"] for page in design["pages"]])
    pages = []
    for page in design["pages"]:
        assigned = [entry for entry in elements if any(place["page_id"] == page["id"] for place in entry["placements"])]
        pages.append(
            {
                **page,
                "status": "COMPLETED",
                "source_pages": mapping_page_sources(page, known, catalogue),
                "elements": assigned,
                "functions": page_functions[page["id"]],
            }
        )
    discarded = [entry for entry in elements if entry["treatment"] == "DISCARD"]
    return finish_stage(
        progress,
        "MAPPING",
        stage,
        {
            "pages": pages,
            "elements": known,
            "element_kinds": {item["id"]: item["kind"] for item in catalogue["items"]},
            "discarded": discarded,
            "routes": routes,
            "function_dispositions": dispositions,
            "corrections": stage["data"].get("corrections", []),
        },
    )
