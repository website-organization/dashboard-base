from copy import deepcopy


def function_retry_state(review):
    execution = deepcopy(review.get("function_execution", {}))
    failures = deepcopy(execution.get("failures", {}))
    for key, issues in execution.get("contract_findings", {}).items():
        if issues:
            failures["contract:" + key] = {"issues": issues}
    if not failures:
        return {}
    keys = {str(key).split(":")[-1] for key in failures}
    if "capture" in keys:
        keys.update(review.get("function_planning", {}).get("pages", {}))
    planning = deepcopy(review.get("function_planning", {}))
    previous = {**review.get("function_planning_previous", {}), **deepcopy(planning.get("pages", {}))}
    planning_errors = {
        str(key).split(":")[-1]
        for key, failure in failures.items()
        if any(
            issue.get("code") in {"FUNCTION_SELECTOR_INVALID", "FUNCTION_PLAN_INVALID", "FUNCTION_PLAN_FIELDS"}
            for issue in (failure.get("issues", []) if isinstance(failure, dict) else failure)
        )
    }
    invalid_proofs = {
        str(key).split(":")[-1] for key, failure in failures.items() if isinstance(failure, dict) and failure.get("code") == "cached-proof-invalid"
    }
    for field in ("pages", "page_inputs"):
        planning[field] = {key: value for key, value in planning.get(field, {}).items() if key not in planning_errors}
    if planning_errors:
        planning["complete"] = False
    execution["pages"] = {key: value for key, value in execution.get("pages", {}).items() if key not in planning_errors | invalid_proofs}
    execution["attempts"] = {key: value for key, value in execution.get("attempts", {}).items() if key not in keys}
    execution.update(current=None, failures={}, contract_findings={}, last_failure=None)
    return {
        "function_planning": planning,
        "function_planning_previous": previous,
        "function_execution": execution,
        "function_planning_corrections": {
            **review.get("function_planning_corrections", {}),
            **{key: {"issues": [failure for name, failure in failures.items() if str(name).split(":")[-1] == key]} for key in planning_errors},
        },
    }
