from app.build_artifact_records import artifact_records
from app.rebuild_plan_candidates import rebuild_candidate_reference
from app.rebuild_plan_delta import position_delta, rebind_plan
from app.source_function_inventory import inventory_digest


def prior_record(build_id, reference):
    row = next(iter(artifact_records("plans", build_id, input_sha256=reference["input_sha256"])), None)
    if row is None or inventory_digest(row.record) != row.record_sha256:
        raise ValueError("Gespeicherter vollständiger Vorgängerplan fehlt oder wurde verändert")
    if row.record.get("status") not in {"READY", "PLANNED"} or row.record.get("input_sha256") != reference["input_sha256"]:
        raise ValueError("Gezielte Planüberarbeitung benötigt ihren eigenen vollständig gespeicherten Vorgängerplan")
    return row.record


def incremental_candidate(build_id, context, prior, dependencies):
    key = "global" if context["page_index"] is None else str(context["page_index"])
    reference = prior.get("proposal_candidates", {}).get(key)
    if reference is None:
        return None
    record = prior_record(build_id, reference)
    identity = reference["original_identity"]
    rows = artifact_records("catalogues", build_id, catalogue_sha256=identity["original_catalogue_sha256"])
    if not rows or inventory_digest(rows[0].catalogue) != identity["original_catalogue_sha256"]:
        raise ValueError("Gezielte Planüberarbeitung benötigt den unveränderten Originalbestand des Vorgängerplans")
    previous = []
    for item in rows[0].catalogue["items"]:
        origins = [origin for origin in item["origins"] if origin["page"] == context["page_index"]]
        if origins:
            previous.append({**item, "origins": origins})
    current = [item for group in context["groups"] for item in group["items"]]
    bindings, delta = position_delta(previous, current)
    changed_dependencies = []
    for index, dependency in dependencies.items():
        old = prior.get("pages", {}).get(str(index))
        if old is None:
            changed_dependencies.append(index)
            continue
        old_record = prior_record(build_id, old)
        for name in ("input_sha256", "record_sha256"):
            if old.get(name) and dependency.get(name):
                bindings[old[name]] = dependency[name]
        if rebind_plan(old_record["plan"], bindings) != dependency["plan"]:
            changed_dependencies.append(index)
    delta["dependencies"] = changed_dependencies
    current_conditions = rebuild_candidate_reference(context)["original_identity"]
    excluded = {"source_sha256", "original_audit_sha256", "original_catalogue_sha256", "coverage_sha256", "groups", "previous_pipeline_findings"}
    delta["conditions"] = [
        name for name in identity.keys() | current_conditions.keys() if name not in excluded and identity.get(name) != current_conditions.get(name)
    ]
    return rebind_plan(record["plan"], bindings), delta
