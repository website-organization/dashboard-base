from app.original_catalogue_storage import load_original_catalogue
from app.source_function_inventory import inventory_digest
from app.website_design_image_identity import design_image_assignments
from app.website_mapping_batch import map_original_batch as map_original_batch
from app.website_mapping_derivations import mapping_functions
from app.website_mapping_evidence import mapping_evidence
from app.website_mapping_functions import original_mapping_functions
from app.website_mapping_image_groups import expand_image_decisions, group_identical_images
from app.website_mapping_media import archived_image_aliases
from app.website_mapping_parallel import assign_mapping_batches
from app.website_mapping_placements import normalize_mapping_placements
from app.website_mapping_policy import mapping_batch_size
from app.website_mapping_routes import mapping_page_sources, mapping_routes
from app.website_media_orders import mapping_media_orders
from app.website_planning_materials import planning_materials
from app.website_planning_state import (
    begin_stage,
    finish_stage,
    planning_corrections,
    record_planning_findings,
    require_stage,
    save_stage,
)
from app.website_planning_validation import validate_mapping
from app.website_project_agents import build_phase_instructions


def prepare_website_mapping(progress):
    design = require_stage(progress, "DESIGN")
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    functions = original_mapping_functions(progress.state["source"], catalogue)
    context = {
        "phase_rules": build_phase_instructions(6, progress.build_id),
        "design": design,
        "source": progress.state["source"],
        "image_aliases": archived_image_aliases(catalogue),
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
    if stage.get("assignment_policy") != 3 or stage.get("finding_policy") != 1 or stage.get("batch_size", 64) != mapping_batch_size:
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
            assignment_policy=3,
            finding_policy=1,
            batch_size=mapping_batch_size,
            completed_batches=[],
            batch_results={},
            batch_failures={},
            function_batches=[],
            current_page=None,
            data={"elements": {}, "functions": functions, "corrections": [], "routes": {}},
        )
    stage = save_stage(progress, "MAPPING", stage, catalogue_sha256=inventory_digest(catalogue), element_total=len(catalogue["items"]))
    assignments = design_image_assignments(design, catalogue, context["source"])
    enriched = {
        **catalogue,
        "items": [
            {**item, **({"design_image_positions": assignments[item["id"]]} if item["id"] in assignments else {})}
            for item in mapping_evidence(progress, catalogue)
        ],
    }
    bundled, members = group_identical_images(enriched, context["source"], context["image_aliases"])
    stage, known = assign_mapping_batches(progress, stage, context, bundled, map_original_batch)
    known = expand_image_decisions(known, members)
    elements = list(known.values())
    media_orders = mapping_media_orders(context["source"], catalogue, elements, design)
    normalized = normalize_mapping_placements(progress, context, {"elements": elements, "findings": []}, catalogue["items"])
    record_planning_findings(progress, "MAPPING", normalized["findings"])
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
    return finish_stage(
        progress,
        "MAPPING",
        stage,
        {
            "media_orders": media_orders,
            "pages": pages,
            "elements": known,
            "element_kinds": {item["id"]: item["kind"] for item in catalogue["items"]},
            "discarded": [entry for entry in elements if entry["treatment"] == "DISCARD"],
            "routes": routes,
            "function_dispositions": dispositions,
            "corrections": stage["data"].get("corrections", []),
        },
    )
