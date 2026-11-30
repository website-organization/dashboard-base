from copy import deepcopy

from app.function_case_dependencies import case_execution_fingerprint
from app.function_case_reuse_evidence import reusable_case_evidence
from app.function_page_reuse import page_execution_fingerprint, previous_page_fingerprint
from app.function_result_protocol import function_result, validate_function_results
from app.function_reuse_history import previous_function_review
from app.media_quality_reuse import rebind_media_quality
from app.panorama_rendered_quality import validate_panorama_media
from app.pipeline_failure_types import round_failures
from app.presentation_attestation import validate_presentation_records
from app.presentation_context import presentation_paths
from app.presentation_reuse import rebind_presentation_views
from app.source_function_inventory import inventory_digest


def reusable_partial_views(build, execution, inventory, page, plan):
    previous = build.review.get("function_execution", {})
    key = str(page["source_page"])
    fingerprint = page_execution_fingerprint(build.review, page, plan)
    if not fingerprint or previous_page_fingerprint(build, page) != fingerprint:
        return []
    receipt = bound_partial_receipt(previous, key)
    payload = build.review.get("function_contracts", {}).get(key, {}).get("payload", {})
    selected = []
    for original in receipt.get("views", []):
        view = deepcopy(original)
        width = view.get("width")
        if width not in {1440, 390} or any(entry["width"] == width for entry in selected):
            continue
        value = {"source_sha256": inventory["source_sha256"], "plan_sha256": inventory_digest(plan), "views": [view]}
        try:
            checked = validate_function_results(
                value,
                plan,
                inventory,
                page,
                tours=payload.get("tours", []),
                downloads=payload.get("downloads", []),
                forms=payload.get("forms", []),
                catalogs=payload.get("catalogs", []),
                collections=payload.get("collections", []),
                presentation_paths=presentation_paths(build.review, page),
                required_widths={width},
            )
            if checked["status"] != "PASSED":
                continue
            rebind_presentation_views(build, execution["identity"], [view])
            rebind_media_quality(build, execution["identity"], [view])
            review = {**build.review, "function_execution": execution}
            validate_presentation_records(build.id, review, page, [view])
            validate_panorama_media(review, build.customer_id, page, [view])
        except round_failures:
            continue
        selected.append(view)
    return selected


def merge_reused_views(proof, current, build):
    key = str(current["page_index"])
    views = build.review.get("function_execution", {}).get("reused_views", {}).get(key, [])
    present = {view.get("width") for view in proof["views"]}
    if any(view["width"] in present for view in views):
        raise ValueError("Browser hat eine bereits versionsgebunden übernommene Ansicht erneut geliefert")
    proof["views"].extend(deepcopy(views))


def reusable_partial_cases(build, inventory, page, plan, execution):
    previous = build.review.get("function_execution", {})
    key = str(page["source_page"])
    receipt = bound_partial_receipt(previous, key)
    baseline = previous_function_review(build.id, build.review)
    if baseline.get("function_execution", {}).get("identity") != previous.get("identity"):
        baseline = {}
    cases = {entry["id"]: entry for entry in plan["cases"]}
    old_cases = {entry["id"]: entry for entry in previous.get("case_plans", {}).get(key, [])}
    selected, evidence = {}, {}
    payload = build.review.get("function_contracts", {}).get(key, {}).get("payload", {})
    for view in receipt.get("views", []):
        if view.get("width") not in {1440, 390}:
            continue
        values = []
        for result in view.get("cases", []):
            scenario = cases.get(result.get("id"))
            if scenario is None or old_cases.get(scenario["id"]) != scenario:
                continue
            try:
                fingerprint = case_execution_fingerprint(build.review, page, scenario)
                old = previous.get("case_dependencies", {}).get(key, {}).get(scenario["id"])
                if old is None and baseline.get("source"):
                    old = case_execution_fingerprint(baseline, page, scenario)
                if not fingerprint or fingerprint != old:
                    continue
                if function_result(result, scenario)["status"] == "PASSED":
                    special = reusable_case_evidence(build, execution, page, scenario, view, payload)
                    for field, proofs in special.items():
                        evidence.setdefault(str(view["width"]), {}).setdefault(field, []).extend(proofs)
                    values.append(deepcopy(result))
            except round_failures:
                continue
        if values:
            selected[str(view["width"])] = values
    if evidence:
        execution.setdefault("reused_case_evidence", {})[key] = evidence
    if selected:
        execution.setdefault("reused_case_origins", {})[key] = {"from": previous.get("identity"), "policy": "case-dependencies-v1"}
    return selected


def bound_partial_receipt(previous, key):
    completed = previous.get("pages", {}).get(key)
    identity = previous.get("identity", {})
    if (
        completed
        and completed.get("source_sha256") == identity.get("source_sha256")
        and completed.get("plan_sha256") == previous.get("plan_hashes", {}).get(key)
    ):
        return completed
    receipt = previous.get("partial_pages", {}).get(key, {})
    identity = previous.get("identity", {})
    if (
        receipt.get("source_sha256") != identity.get("source_sha256")
        or receipt.get("plan_sha256") != previous.get("plan_hashes", {}).get(key)
        or receipt.get("build_id") != identity.get("build_id")
        or receipt.get("page_index") != int(key)
    ):
        return {}
    return receipt
