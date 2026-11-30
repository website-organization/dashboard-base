from app.function_case_protocol import validate_function_plan
from app.function_component_scope import scoped_function_components
from app.function_download_files import describe_download_files
from app.function_inventory import function_inventory
from app.function_map_contract import function_map_contract
from app.function_page_ownership import prepare_page_ownership
from app.function_page_plan import page_function_plan
from app.function_planning_instructions import function_instructions
from app.function_planning_state import initial_function_planning
from app.function_previous_plan import previous_function_plan
from app.function_previous_requirements import planning_requirement_matches
from app.function_rebuild_plan import function_rebuild_plan
from app.function_reuse_requirements import planning_requirements
from app.function_shared_requirements import shared_page_requirements
from app.pipeline_round_actions import record_round_finding, round_failures, run_round_action
from app.rebuild_source_projection import planned_original_source
from app.source_download_urls import source_download_urls
from app.source_function_evidence import source_function_evidence
from app.source_function_inventory import inventory_digest
from app.source_function_scope import page_function_files
from app.test_planning_progress import initialize_test_planning, test_planning_step, track_test_page


def prepare_source_function_plans(progress, workspace, components=None):
    original_source, site_sha256 = planned_original_source(progress.state), workspace.fingerprint()
    run_round_action(progress, 3, "page_ownership", lambda: prepare_page_ownership(progress))
    inventory = function_inventory(progress.state)
    information = [
        {key: entry[key] for key in ["url", "source_urls", "source_information"] if key in entry}
        for entry in progress.state.get("media_library", [])
        if entry.get("source_information")
    ]
    download_files = run_round_action(progress, 3, "function_download_files", lambda: describe_download_files(progress.state, workspace)) or {}
    downloads = [
        {**entry, **({"generated": download_files.get(entry["path"])} if entry.get("kind") == "HTML_PAGE" else {})}
        for entry in progress.state.get("source_downloads", [])
    ]
    form_backend, components_sha256, identity, saved, known, known_inputs, plans, support, inputs = initial_function_planning(
        progress.state, inventory, site_sha256, components, information, downloads, function_instructions
    )
    revisions = list(saved.get("revisions", []))
    blocked = {}
    requirement_inputs = {}
    shared_requirements = shared_page_requirements(progress.state)
    initialize_test_planning(progress, inventory["pages"])
    for page in inventory["pages"]:
        key = str(page["source_page"])
        with track_test_page(progress, page, plans, blocked):
            progress.verify()
            try:
                test_planning_step("Originalfunktionen und gemeinsame Komponenten zuordnen")
                original = original_source["pages"][page["source_page"]]
                own_components = scoped_function_components(workspace, page, components)
                urls = {entry["url"] for entry in original.get("media", [])}
                facts = [entry for entry in information if urls & {entry["url"], *entry.get("source_urls", [])}]
                bindings = [
                    entry for field in ["catalog_bindings", "map_bindings", "interaction_bindings"] for entry in progress.state.get(field, [])
                ]
                test_planning_step("Zugehörige HTML-, Skript- und Mediendateien zusammenstellen")
                files = page_function_files(workspace, page["path"], bindings)
                download_urls = set(source_download_urls({"pages": [original]}))
                own_downloads = [entry for entry in downloads if entry["url"] in download_urls]
                approved = function_rebuild_plan(progress.state, page["source_page"])
                extra = [
                    {"path": capability["source"]["target_path"], "content": capability["source"]["html"]}
                    for capability in page["capabilities"]
                    if capability["source"].get("generated_page") and "html" in capability["source"]
                ]
                for entry in extra:
                    for file in page_function_files(workspace, entry["path"], bindings):
                        if file["path"] not in {own["path"] for own in files}:
                            files.append(file)
                inputs[key] = inventory_digest(
                    {
                        "policy": 1,
                        "page": page,
                        "original": original,
                        "files": files,
                        "components": own_components,
                        "facts": facts,
                        "manufacturer_evidence": source_function_evidence(page),
                        "original_downloads": own_downloads,
                        "approved_rebuild_plan": approved,
                        **function_map_contract(page),
                    }
                )
                requirement_inputs[key] = planning_requirements(page, original, facts, own_downloads, approved, shared_requirements)
                reuse = planning_requirement_matches(progress, key, requirement_inputs[key], saved)
                if key in plans and known_inputs.get(key) == inputs[key]:
                    validate_function_plan(plans[key], {"pages": [page]})
                    continue
                if key in known and (known_inputs.get(key) == inputs[key] or reuse):
                    plans[key] = validate_function_plan(known[key], {"pages": [page]})
                else:
                    test_planning_step("Prüffälle und Modelleingabe vorbereiten")
                    changes = []
                    plans[key] = page_function_plan(
                        page,
                        original,
                        files,
                        support,
                        own_components,
                        facts,
                        own_downloads,
                        approved,
                        known.get(key, previous_function_plan(progress.state, key)),
                        changes,
                    )
                    revisions.extend({"page": key, "round": progress.state.get("pipeline", {}).get("round"), **change} for change in changes)
                    progress.state["function_planning_corrections"] = {
                        name: value for name, value in progress.state.get("function_planning_corrections", {}).items() if name != key
                    }
            except round_failures as error:
                feedback = record_round_finding(progress, 3, "function_plan_" + key, error)
                blocked[key] = feedback
                plans.pop(key, None)
                inputs.pop(key, None)
            if workspace.fingerprint() != site_sha256:
                raise ValueError("Website hat sich während der unabhängigen Funktionsplanung geändert")
            saved = {
                "policy": inventory["policy"],
                **identity,
                "pages": plans,
                "page_inputs": inputs,
                "requirement_inputs": requirement_inputs,
                "components_sha256": components_sha256,
                "form_backend": form_backend,
                "support_scripts": support,
                "revisions": revisions,
                "download_files": download_files,
                "complete": len(plans) == len(inventory["pages"]) and not blocked,
                "blocked_pages": blocked,
            }
            progress.save("FUNCTIONS_PLANNED", function_planning=saved)
    result = {
        **saved,
        **identity,
        "pages": plans,
        "page_inputs": inputs,
        "requirement_inputs": requirement_inputs,
        "download_files": download_files,
        "components_sha256": components_sha256,
        "form_backend": form_backend,
        "complete": len(plans) == len(inventory["pages"]) and not blocked,
        "blocked_pages": blocked,
    }
    if result != saved:
        progress.save("FUNCTIONS_PLANNED", function_planning=result)
    return result
