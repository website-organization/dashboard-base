import secrets

from app.job_deferred import JobDeferred
from app.source_audit_archive import release_original_archive
from app.source_audit_requests import original_audit_requests, original_dependency_origins, runtime_resource_types
from app.source_function_execution import remove_function_request
from app.source_function_inventory import inventory_digest
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import prepare_source_resources
from app.source_scripts import script_origin


def observed_original_dependencies(progress, state, current, views):
    source = progress.state["source"]
    index = current["page_index"]
    page = source["pages"][index]
    prior = progress.state.get("original_dependencies", [])
    known = {entry["url"] for entry in original_resource_index(source, prior)}
    origins = original_dependency_origins(page)
    discovered = {}
    for view, _ in views:
        for request in original_audit_requests(view["requests"]):
            if request["status"] != "MISSING" or request["method"] != "GET" or request["resource_type"] not in runtime_resource_types:
                continue
            address = request["url"]
            if address in known or script_origin(address) not in origins:
                continue
            key = address, request["resource_type"]
            entry = discovered.setdefault(
                key,
                {
                    "page_index": index,
                    "url": address,
                    "resource_type": request["resource_type"],
                    "audit_id": current["id"],
                    "manifest_sha256": state["archive"]["sha256"],
                    "document_sha256": page["document_sha256"],
                    "source_sha256": inventory_digest(source),
                    "widths": [],
                },
            )
            if view["width"] not in entry["widths"]:
                entry["widths"].append(view["width"])
    observations = [*prior, *discovered.values()]
    original_resource_index(source, observations)
    return observations if discovered else None


def prepare_original_dependencies(progress, state, current, views, requests):
    observations = observed_original_dependencies(progress, state, current, views)
    if observations is None:
        return False
    key = str(current["page_index"])
    rounds = dict(state.get("dependency_rounds", {}))
    count = rounds.get(key, 0)
    if type(count) is not int or not 0 <= count < 16:
        raise ValueError("Originalbrowser benötigt eine gezielte Klärung seiner fortlaufend neu angeforderten Abhängigkeiten")
    rounds[key] = count + 1
    progress.save("SOURCE_AUDIT", original_dependencies=observations)
    prepare_source_resources(progress, requests)
    prior_archive = state["id"]
    state.update(
        id=secrets.token_hex(16),
        current=None,
        dependency_rounds=rounds,
        resources_sha256=inventory_digest(progress.state["original_resources"]),
    )
    state.pop("archive", None)
    state["attempts"][key] -= 1
    progress.save("SOURCE_AUDIT", original_audit=state)
    remove_function_request(requests, current["id"])
    release_original_archive(requests, prior_archive)
    raise JobDeferred("SOURCE_AUDIT_DEPENDENCIES", 1)
