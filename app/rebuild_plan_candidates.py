from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.rebuild_component_history import component_file_identity
from app.rebuild_navigation_candidate import apply_navigation_titles, predecessor_navigation_titles
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_function_inventory import inventory_digest


def bound_implementation(materials, components):
    bindings = {key: materials[key] for key in ("panoramas", "catalogs", "location_collections", "interactions") if materials.get(key)}
    return inventory_digest({"bindings": bindings, "components": components}) if bindings else None


def matching_component_projection(before, current, materials, previous_materials):
    if not isinstance(before, dict) or "bound_implementation" not in before or "bound_implementation" not in current:
        return before
    if before["bound_implementation"] == current["bound_implementation"]:
        return before
    full = previous_materials.get("components") or []
    scoped = materials.get("components") or []
    if not full or len(full) != len(scoped) or previous_materials.get("components_sha256") != materials.get("components_sha256"):
        return before
    if any("content" not in entry and "source_sha256" not in entry for entry in full):
        return before
    if not all(a == b or component_file_identity(a) == b for a, b in zip(full, scoped, strict=True)):
        return before
    if before["bound_implementation"] != bound_implementation(materials, full):
        return before
    return {**before, "bound_implementation": current["bound_implementation"]}


def rebuild_candidate_reference(context):
    fields = ["source_sha256", "original_audit_sha256", "original_catalogue_sha256", "page_index", "coverage_sha256", "path"]
    original = {key: context[key] for key in fields}
    original.update({key: inventory_digest(context.get(key)) for key in ["groups", "capabilities", "text_delivery"]})
    evidence = (
        "removable_failed_images",
        "removable_empty_links",
        "static_alias_entries",
        "linked_booklets",
        "linked_model_viewers",
        "verified_image_recoveries",
        "missing_source_information",
        "previous_pipeline_findings",
    )
    original.update({key: inventory_digest(context[key]) for key in evidence if context.get(key)})
    materials = context.get("prepared_materials") or {}
    if service := materials.get("preview_form_service"):
        original["preview_form_service"] = inventory_digest(service)
    components = [entry for entry in materials.get("components", []) if "content" in entry or "source_sha256" in entry]
    if implementation := bound_implementation(materials, components):
        original["bound_implementation"] = implementation
    return {"input_sha256": inventory_digest(context), "original_identity": original}


def current_rebuild_summary(build_id, page_index, reference, expected):
    if expected is None or expected["input_sha256"] == reference["input_sha256"]:
        return expected
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(
            WebsiteRebuildPlan.build_id == build_id,
            WebsiteRebuildPlan.page_index == (-1 if page_index is None else page_index),
            WebsiteRebuildPlan.input_sha256 == expected["input_sha256"],
        )
    )
    if row is None or row.record_sha256 != expected["record_sha256"] or inventory_digest(row.record) != row.record_sha256:
        raise ValueError("Früherer Nachbauplan des geänderten Originalbereichs fehlt oder wurde verändert")
    return None


def load_rebuild_candidate(build_id, context, previous):
    key = "global" if context["page_index"] is None else str(context["page_index"])
    reference = previous.get("proposal_candidates", {}).get(key)
    current = rebuild_candidate_reference(context)
    if not isinstance(reference, dict):
        return None
    original = reference.get("original_identity")
    compatible = matching_component_projection(
        original, current["original_identity"], context.get("prepared_materials") or {}, previous.get("materials") or {}
    )
    titles = []
    if compatible != current["original_identity"]:
        titles = predecessor_navigation_titles(context, compatible, current["original_identity"])
        if not titles:
            return None
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(
            WebsiteRebuildPlan.build_id == build_id,
            WebsiteRebuildPlan.page_index == (-1 if context["page_index"] is None else context["page_index"]),
            WebsiteRebuildPlan.input_sha256 == reference.get("input_sha256"),
        )
    )
    legacy = previous.get("failed_attempt") or {}
    if row is None and legacy.get("phase") == "PROPOSAL" and legacy.get("input_sha256") == reference.get("input_sha256"):
        return None
    if row is None or row.record_sha256 != inventory_digest(row.record):
        raise ValueError("Früherer eigener Nachbauvorschlag fehlt oder wurde verändert")
    if row.record.get("input_sha256") != row.input_sha256:
        raise ValueError("Früherer Nachbauvorschlag gehört nicht zu seinen gesicherten Eingaben")
    plan = deepcopy(row.record["plan"])
    if (titles or compatible != original) and row.record.get("status") not in {"READY", "PLANNED"}:
        return None
    if titles:
        apply_navigation_titles(plan, titles)
    try:
        validate_rebuild_plan(plan, context)
    except (KeyError, TypeError, ValueError):
        return None
    return plan
