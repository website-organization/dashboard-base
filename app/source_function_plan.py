from app.agent_assessment import assess_source_functions
from app.function_case_protocol import validate_function_plan
from app.function_download_files import function_download_files
from app.function_plan_schema import function_plan_schema
from app.function_planning_instructions import function_instructions
from app.rebuild_source_projection import planned_original_source
from app.source_download_urls import source_download_urls
from app.source_function_components import function_component_brief, function_website_identity
from app.source_function_evidence import source_function_evidence
from app.source_function_forms import function_form_identity
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_function_scope import page_function_files
from app.static_text_targets import static_text_targets


def assessed_function_plan(prompt, inventory):
    for attempt in range(2):
        candidate = assess_source_functions(prompt, function_plan_schema())
        try:
            return validate_function_plan(candidate, inventory)
        except ValueError as error:
            if attempt:
                raise
            prompt = {**prompt, "validation_feedback": {"message": str(error), "previous_response": candidate}}
    raise ValueError("Originalfunktions-Prüfprogramm wurde nicht vollständig erstellt")


def page_function_plan(inventory_page, original_page, website_files, support_cache=None, components=None, information=None, downloads=None):
    cache = support_cache if support_cache is not None else {}
    required, retained = [], []
    for capability in inventory_page["capabilities"]:
        cacheable = capability["kind"] == "SCRIPT" and capability["source"].get("url") is not None
        known = cache.get(inventory_digest(capability["source"])) if cacheable else None
        if known:
            retained.append({"id": capability["id"], "status": "SUPPORT_ONLY", "reason": known, "case_ids": []})
        else:
            required.append(capability)
    partial = {**inventory_page, "capabilities": required}
    inventory = {"pages": [partial]}
    if required:
        prompt = {
            "instructions": function_instructions,
            "inventory": inventory,
            "original_page": original_page,
            "website_files": website_files,
            "static_text_targets": static_text_targets(website_files),
            "shared_components": function_component_brief(components or []),
            "original_media_information": information or [],
            "manufacturer_evidence": source_function_evidence(partial),
            "original_downloads": downloads or [],
            "map_replacements": inventory_page.get("maps", []),
        }
        generated = assessed_function_plan(prompt, inventory)
    else:
        generated = {"capabilities": [], "cases": []}
    result = {**generated, "capabilities": [*retained, *generated["capabilities"]]}
    result = validate_function_plan(result, {"pages": [inventory_page]})
    sources = {entry["id"]: entry for entry in required}
    for entry in generated["capabilities"]:
        if entry["status"] == "SUPPORT_ONLY" and sources[entry["id"]]["source"].get("url") is not None:
            cache[inventory_digest(sources[entry["id"]]["source"])] = entry["reason"]
    return result


def prepare_source_function_plans(progress, workspace, components=None):
    original_source, site_sha256 = planned_original_source(progress.state), workspace.fingerprint()
    inventory = source_function_inventory(original_source)
    information = [
        {key: entry[key] for key in ["url", "source_urls", "source_information"] if key in entry}
        for entry in progress.state.get("media_library", [])
        if entry.get("source_information")
    ]
    download_files = function_download_files(progress.state, workspace)
    downloads = [
        {**entry, **({"generated": download_files[entry["path"]]} if entry.get("kind") == "HTML_PAGE" else {})}
        for entry in progress.state.get("source_downloads", [])
    ]
    form_backend, components_sha256 = function_form_identity(progress.state), inventory_digest(components or [])
    website_sha256 = function_website_identity(site_sha256, components or [], information, downloads, form_backend)
    planner_sha256 = inventory_digest({"instructions": function_instructions, "schema": function_plan_schema()})
    saved = progress.state.get("function_planning", {})
    identity = {"source_sha256": inventory["source_sha256"], "website_sha256": website_sha256, "planner_sha256": planner_sha256}
    compatible = saved.get("planner_sha256") == planner_sha256
    known = saved.get("pages", {}) if compatible else {}
    known_inputs = saved.get("page_inputs", {}) if compatible else {}
    if all(saved.get(key) == value for key, value in identity.items()):
        plans, support = dict(saved.get("pages", {})), dict(saved.get("support_scripts", {}))
    else:
        plans, support = {}, dict(saved.get("support_scripts", {})) if compatible else {}
    inputs = {key: known_inputs[key] for key in plans if key in known_inputs}
    for page in inventory["pages"]:
        key = str(page["source_page"])
        if key in plans and key in inputs:
            validate_function_plan(plans[key], {"pages": [page]})
            continue
        progress.verify()
        original = original_source["pages"][page["source_page"]]
        urls = {entry["url"] for entry in original.get("media", [])}
        facts = [entry for entry in information if urls & {entry["url"], *entry.get("source_urls", [])}]
        files = page_function_files(workspace, page["path"], [*progress.state.get("catalog_bindings", []), *progress.state.get("map_bindings", [])])
        download_urls = set(source_download_urls({"pages": [original]}))
        own_downloads = [entry for entry in downloads if entry["url"] in download_urls]
        inputs[key] = inventory_digest(
            {
                "policy": 1,
                "page": page,
                "original": original,
                "files": files,
                "components": components,
                "facts": facts,
                "manufacturer_evidence": source_function_evidence(page),
                "original_downloads": own_downloads,
            }
        )
        if key in plans:
            validate_function_plan(plans[key], {"pages": [page]})
            continue
        if key in known and known_inputs.get(key) == inputs[key]:
            plans[key] = validate_function_plan(known[key], {"pages": [page]})
        else:
            plans[key] = page_function_plan(page, original, files, support, components, facts, own_downloads)
        if workspace.fingerprint() != site_sha256:
            raise ValueError("Website hat sich während der unabhängigen Funktionsplanung geändert")
        saved = {
            "policy": inventory["policy"],
            **identity,
            "pages": plans,
            "page_inputs": inputs,
            "components_sha256": components_sha256,
            "form_backend": form_backend,
            "support_scripts": support,
            "download_files": download_files,
            "complete": len(plans) == len(inventory["pages"]),
        }
        progress.save("FUNCTIONS_PLANNED", function_planning=saved)
    if (
        inputs != saved.get("page_inputs", {})
        or download_files != saved.get("download_files", {})
        or components_sha256 != saved.get("components_sha256")
        or form_backend != saved.get("form_backend")
    ):
        saved = {
            **saved,
            "page_inputs": inputs,
            "download_files": download_files,
            "components_sha256": components_sha256,
            "form_backend": form_backend,
        }
        progress.save("FUNCTIONS_PLANNED", function_planning=saved)
    return saved
