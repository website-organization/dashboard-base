from copy import deepcopy

from app.artifact_dependencies import page_artifact_files
from app.function_reuse_history import previous_function_review
from app.function_reuse_requirements import contract_requirements, page_requirements
from app.media_quality_reuse import rebind_media_quality
from app.presentation_reuse import rebind_presentation_views
from app.source_function_inventory import inventory_digest


def page_execution_fingerprint(review, page, plan, include_plan=True):
    files = review.get("validated_artifact", {}).get("files", {})
    selected = page_artifact_files(review, page, plan)
    if any(step["kind"] == "frame" and step["value"].startswith(("https://", "http://")) for case in plan["cases"] for step in case["steps"]):
        return None
    return (
        inventory_digest(
            {
                "policy": 4,
                "files": selected,
                "original": review["source"]["pages"][page["source_page"]],
                "plan": plan if include_plan else None,
                "requirements": page_requirements(review, page),
                "contracts": contract_requirements(
                    {
                        key: value
                        for key, value in review.get("function_contracts", {}).get(str(page["source_page"]), {}).get("payload", {}).items()
                        if key
                        not in ({"source_sha256", "plan_sha256"} if include_plan else {"source_sha256", "plan_sha256", "cases", "blocked_cases"})
                    }
                ),
                "program": review.get("function_planning", {}).get("program_sha256"),
            }
        )
        if files
        else None
    )


def reusable_page(build, execution, page, plan):
    previous = build.review.get("function_execution", {})
    key = str(page["source_page"])
    fingerprint = page_execution_fingerprint(build.review, page, plan)
    old = previous.get("pages", {}).get(key)
    old_fingerprint = previous_page_fingerprint(build, page)
    if not fingerprint or not old or old_fingerprint != fingerprint:
        return None
    result = deepcopy(old)
    rebind_presentation_views(build, execution["identity"], result["views"])
    rebind_media_quality(build, execution["identity"], result["views"])
    result.update(source_sha256=execution["identity"]["source_sha256"], plan_sha256=inventory_digest(plan))
    execution.setdefault("reused_pages", {})[key] = {"from": previous["identity"], "fingerprint": fingerprint}
    return result


def previous_page_fingerprint(build, page):
    previous = build.review.get("function_execution", {})
    key = str(page["source_page"])
    if previous.get("fingerprint_policy") == 4:
        return previous.get("page_inputs", {}).get(key)
    baseline = previous_function_review(build.id, build.review)
    if baseline.get("function_execution", {}).get("identity") != previous.get("identity"):
        return None
    old_plan = baseline.get("function_planning", {}).get("pages", {}).get(key)
    return page_execution_fingerprint(baseline, page, old_plan) if old_plan else None
