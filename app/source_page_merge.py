import secrets

from app.source_audit_execution import original_audit_identity
from app.source_capture_build import prepare_source_capture
from app.source_content import describe_source_content
from app.source_function_inventory import inventory_digest
from app.source_page_archive import merge_page_archives
from app.source_page_documents import merge_page_documents
from app.source_page_groups import captured_goal_groups
from app.source_page_records import bind_page_records
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import captured_original_resources


def merge_page_capture(coordinator, workspace, repository):
    progress = coordinator.progress
    goals = [goal for goal in coordinator.goals.values() if goal.get("state", {}).get("source", {}).get("pages")]
    if not goals:
        raise ValueError("Keine lesbare Originalseite erfasst")

    def collect(url, archive_directory):
        return describe_source_content(merge_page_archives(coordinator, archive_directory))

    prepare_source_capture(progress, workspace, repository, workspace.root, collect)
    source = progress.state["source"]
    groups = captured_goal_groups(coordinator.goals)
    positions = {id(goal): index for index, group in enumerate(groups) for _, goal in group}
    selected = {id(group[0][1]) for group in groups}
    document_hashes = {page["url"]: page["document_sha256"] for page in source["pages"]}
    digest, dependencies, responses, bindings, views, summaries, failures = inventory_digest(source), [], {}, [], [], {}, {}
    for goal in goals:
        index = positions[id(goal)]
        state = goal["state"]
        original = state["source"]
        old = inventory_digest(original)
        bindings.append((old, digest, None))
        if id(goal) in selected:
            views.append((old, digest, index))
            dependencies.extend({**entry, "page_index": index, "source_sha256": digest} for entry in state.get("original_dependencies", []))
        for url, entry in state.get("original_resources", {}).get("responses", {}).items():
            if url in document_hashes and entry.get("sha256") != document_hashes[url]:
                continue
            previous = responses.get(url)
            if previous is None or entry.get("status") == "CAPTURED":
                responses[url] = entry
        audit = state.get("original_audit", {})
        if id(goal) not in selected:
            continue
        if summary := audit.get("pages", {}).get("0"):
            summaries[str(index)] = summary
        if failure := audit.get("failures", {}).get("0"):
            failures[str(index)] = failure
        elif goal["status"] == "FAILED":
            failures[str(index)] = {"url": goal["url"], "reason": goal["error"]}
    bind_page_records(progress.build_id, bindings, views, document_hashes)
    index = original_resource_index(source, dependencies)
    urls = {entry["url"] for entry in index}
    responses = {url: entry for url, entry in responses.items() if url in urls}
    for url, entry in captured_original_resources(progress.build_id, digest, urls).items():
        responses[url] = entry
    resources = {
        "policy": 1,
        "source_sha256": digest,
        "index": index,
        "responses": responses,
        "coverage_complete": set(responses) == urls,
        "original_inventory_approved": False,
        "resume_stage": "SOURCE_READY",
        "unavailable": [entry["id"] for entry in index if responses.get(entry["url"], {}).get("status") == "UNAVAILABLE"],
    }
    audit = {
        **original_audit_identity(source, resources, progress.state.get("source_intent_policy") == 1),
        "id": secrets.token_hex(16),
        "pages": summaries,
        "current": None,
        "attempts": {},
        "attempt_round": progress.state.get("pipeline", {}).get("round", 0),
        "failures": failures,
        "complete": len(summaries) == len(groups) and not failures,
    }
    backups = {}
    for goal in goals:
        backups.update(goal["state"].get("umap_backups", {}))
    progress.save("SOURCE_DOM_READY", original_resources=resources, original_dependencies=dependencies, original_audit=audit, umap_backups=backups)
    merge_page_documents(progress, [goal["state"] for goal in goals])
    progress.save("SOURCE_DOM_READY", source_page_capture_complete=True)
