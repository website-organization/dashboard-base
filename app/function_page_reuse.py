from copy import deepcopy

from app.presentation_reuse import rebind_presentation_views
from app.source_function_inventory import inventory_digest


def page_execution_fingerprint(review, page, plan):
    files = review.get("validated_artifact", {}).get("files", {})
    selected = {name: digest for name, digest in files.items() if name != ".website-release.json"}
    state = review.get("rebuild_plan", {})
    return (
        inventory_digest(
            {
                "policy": 2,
                "files": selected,
                "page_input": review.get("function_planning", {}).get("page_inputs", {}).get(str(page["source_page"])),
                "original": review["source"]["pages"][page["source_page"]],
                "plan": plan,
                "global_plan": state.get("pages", {}).get("global"),
                "update": review.get("update_plan"),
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
    if any(view.get(name) for view in old["views"] for name in ("panoramas", "downloads", "forms", "catalogs", "collections")):
        return None
    if any(target.get("review", {}).get("partitions") for view in old["views"] for target in view.get("presentation", [])):
        return None
    result = deepcopy(old)
    rebind_presentation_views(build, execution["identity"], result["views"])
    result.update(source_sha256=execution["identity"]["source_sha256"], plan_sha256=inventory_digest(plan))
    execution.setdefault("reused_pages", {})[key] = {"from": previous["identity"], "fingerprint": fingerprint}
    return result
