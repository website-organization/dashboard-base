from copy import deepcopy

from app.artifact_dependencies import page_artifact_files
from app.function_shared_requirements import shared_page_requirements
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
                "policy": 3,
                "files": selected,
                "page_input": review.get("function_planning", {}).get("page_inputs", {}).get(str(page["source_page"])),
                "original": review["source"]["pages"][page["source_page"]],
                "plan": plan if include_plan else None,
                "shared_requirements": shared_page_requirements(review),
                "contracts": {
                    key: value
                    for key, value in review.get("function_contracts", {}).get(str(page["source_page"]), {}).get("payload", {}).items()
                    if key not in ({"source_sha256", "plan_sha256"} if include_plan else {"source_sha256", "plan_sha256", "cases", "blocked_cases"})
                },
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
    if not fingerprint or not old or previous.get("page_inputs", {}).get(key) != fingerprint:
        return None
    result = deepcopy(old)
    rebind_presentation_views(build, execution["identity"], result["views"])
    rebind_media_quality(build, execution["identity"], result["views"])
    result.update(source_sha256=execution["identity"]["source_sha256"], plan_sha256=inventory_digest(plan))
    execution.setdefault("reused_pages", {})[key] = {"from": previous["identity"], "fingerprint": fingerprint}
    return result
