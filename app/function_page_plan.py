from app.acceptance_criteria import criteria
from app.function_case_paths import required_case_paths
from app.function_case_protocol import validate_function_plan
from app.function_map_contract import function_map_contract
from app.function_plan_assessment import assessed_function_plan
from app.function_plan_revision import revise_function_plan
from app.function_planning_instructions import function_instructions
from app.source_function_components import function_component_brief
from app.source_function_evidence import source_function_evidence
from app.source_function_inventory import inventory_digest
from app.static_text_targets import static_text_targets


def page_function_plan(
    inventory_page,
    original_page,
    website_files,
    support_cache=None,
    components=None,
    information=None,
    downloads=None,
    approved_rebuild_plan=None,
    previous=None,
    revisions=None,
):
    cache = support_cache if support_cache is not None else {}
    required, retained = [], []
    for capability in inventory_page["capabilities"]:
        cacheable = capability["kind"] == "SCRIPT" and capability["source"].get("url") is not None
        known = (
            cache.get(
                inventory_digest(
                    {
                        "source": capability["source"],
                        "original": original_page,
                        "files": website_files,
                        "components": components,
                        "facts": information,
                        "plan": approved_rebuild_plan,
                    }
                )
            )
            if cacheable
            else None
        )
        if known:
            retained.append({"id": capability["id"], "status": "SUPPORT_ONLY", "reason": known, "case_ids": []})
        else:
            required.append(capability)
    partial = {**inventory_page, "capabilities": required}
    inventory = {"pages": [partial]}
    if required:
        prompt = {
            "instructions": function_instructions,
            "acceptance_criteria": list(criteria),
            "inventory": inventory,
            "case_start_paths": {key: sorted(paths) for key, paths in required_case_paths(inventory).items()},
            "case_start_path_policy": (
                "Jeder einer capability zugeordnete Fall muss mit seinem path in deren case_start_paths beginnen. "
                "additional_paths sind keine pauschale Erlaubnis für jede Funktion. source.target_path bindet erzeugte "
                "Funktionen an ihr konkretes eigenes Dokument. Verwende getrennte Fälle für verschiedene gebundene Startpfade."
            ),
            "original_page": original_page,
            "website_files": website_files,
            "static_text_targets": static_text_targets(website_files),
            "shared_components": function_component_brief(components or []),
            "original_media_information": information or [],
            "manufacturer_evidence": source_function_evidence(partial),
            "original_downloads": downloads or [],
            "map_replacements": inventory_page.get("maps", []),
            **function_map_contract(inventory_page),
            "approved_rebuild_plan": approved_rebuild_plan,
        }
        if previous is not None:
            generated = revise_function_plan(prompt, inventory, previous, revisions)
        else:
            generated = assessed_function_plan(prompt, inventory)
    else:
        generated = {"capabilities": [], "cases": []}
    result = validate_function_plan({**generated, "capabilities": [*retained, *generated["capabilities"]]}, {"pages": [inventory_page]})
    sources = {entry["id"]: entry for entry in required}
    for entry in generated["capabilities"]:
        if entry["status"] == "SUPPORT_ONLY" and sources[entry["id"]]["source"].get("url") is not None:
            cache[
                inventory_digest(
                    {
                        "source": sources[entry["id"]]["source"],
                        "original": original_page,
                        "files": website_files,
                        "components": components,
                        "facts": information,
                        "plan": approved_rebuild_plan,
                    }
                )
            ] = entry["reason"]
    return result
