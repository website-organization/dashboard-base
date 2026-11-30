from copy import deepcopy

from app.function_rebuild_plan import function_rebuild_plan
from app.function_shared_requirements import shared_page_requirements
from app.source_function_inventory import inventory_digest

metadata_groups = {"ARCHIVE_INTEGRITY", "ARCHIVED_RESPONSE", "INTERACTION_COVERAGE", "RESOURCE", "SNAPSHOT", "SOURCE", "DOCUMENT"}


def substantive_requirements(value):
    if isinstance(value, list):
        return [substantive_requirements(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {
        key: substantive_requirements(item)
        for key, item in value.items()
        if key not in {"reason", "checked_at", "captured_at", "capture_id", "input_sha256", "record_sha256", "build_id"}
    }


def plan_requirements(approved, shared=False):
    approved = approved or {}
    plan = approved.get("plan") or {}
    if "page_index" not in plan:
        return substantive_requirements(approved)
    positions = approved.get("overridden_positions", {})
    groups = plan.get("groups", [])
    overrides = plan.get("overrides", [])
    if shared:
        groups = [group for group in groups if group.get("kind") not in metadata_groups]
        overrides = [entry for entry in overrides if positions.get(entry.get("id"), {}).get("kind") not in metadata_groups]
    return substantive_requirements(
        {
            "layout": plan.get("layout"),
            "groups": groups,
            "overrides": overrides,
            "capabilities": plan.get("capabilities", []),
            "findings": plan.get("findings", []),
            "shared_changes": approved.get("shared_changes", []),
        }
    )


def planning_requirements(page, original, facts, downloads, approved, shared):
    page = deepcopy(page)
    for capability in page.get("capabilities", []):
        source = capability.get("source", {})
        if source.get("generated_page"):
            source.pop("html", None)
            source.pop("ownership", None)
    downloads = [{key: value for key, value in entry.items() if key != "generated"} for entry in downloads]
    return inventory_digest(
        {
            "policy": 1,
            "page": substantive_requirements(page),
            "original": original,
            "facts": facts,
            "downloads": downloads,
            "plan": plan_requirements(approved),
            "shared": plan_requirements(shared, shared=True),
        }
    )


def page_requirements(review, page):
    return {
        "page": plan_requirements(function_rebuild_plan(review, page["source_page"])),
        "shared": plan_requirements(shared_page_requirements(review), shared=True),
    }


def contract_requirements(value):
    if isinstance(value, list):
        return [contract_requirements(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {key: contract_requirements(item) for key, item in value.items() if key not in {"source_sha256", "plan_sha256", "build_id"}}
