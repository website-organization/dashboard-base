from copy import deepcopy


def function_retry_state(review):
    execution = deepcopy(review.get("function_execution", {}))
    failures = {**execution.get("failures", {}), **execution.get("contract_findings", {})}
    if not failures:
        return {}
    keys = {str(key).split(":")[-1] for key in failures}
    if "capture" in keys:
        keys.update(review.get("function_planning", {}).get("pages", {}))
    planning = deepcopy(review.get("function_planning", {}))
    previous = {**review.get("function_planning_previous", {}), **deepcopy(planning.get("pages", {}))}
    planning_errors = {
        key
        for key, failure in failures.items()
        if isinstance(failure, dict)
        and failure.get("code") == "cached-proof-invalid"
        or any(
            issue.get("code") in {"FUNCTION_SELECTOR_INVALID", "FUNCTION_PLAN_INVALID", "FUNCTION_PLAN_FIELDS"}
            for issue in (failure.get("issues", []) if isinstance(failure, dict) else failure)
        )
    }
    for field in ("pages", "page_inputs"):
        planning[field] = {key: value for key, value in planning.get(field, {}).items() if key not in planning_errors}
    if planning_errors:
        planning["complete"] = False
    execution["pages"] = {key: value for key, value in execution.get("pages", {}).items() if key not in planning_errors}
    execution["attempts"] = {key: value for key, value in execution.get("attempts", {}).items() if key not in keys}
    execution.update(current=None, failures={}, contract_findings={}, last_failure=None)
    return {
        "function_planning": planning,
        "function_planning_previous": previous,
        "function_execution": execution,
        "function_planning_corrections": {
            **review.get("function_planning_corrections", {}),
            **{key: deepcopy(failures[key]) for key in planning_errors},
        },
    }
