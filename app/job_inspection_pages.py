import hashlib
import json


def case_result(record, case):
    if not isinstance(record, dict) or record.get("id") != case["id"] or record.get("status") not in {"PASSED", "FAILED"}:
        return False
    completed, duration = record.get("completed_steps"), record.get("duration_ms")
    if type(completed) is not int or not 0 <= completed <= len(case.get("steps", [])) or type(duration) is not int or duration < 0:
        return False
    if record["status"] == "PASSED":
        return completed == len(case.get("steps", [])) and record.get("error") is None and record.get("failed_step") is None
    return record.get("failed_step") == completed and isinstance(record.get("error"), str)


def inspection_pages(review):
    plan = review.get("acceptance", {}).get("plan") or {}
    planning = review.get("function_planning", {})
    plans = plan.get("function_plans", planning.get("pages", {}))
    execution = review.get("function_execution", {})
    identity = execution.get("identity", {})
    matched = bool(identity) and identity.get("source_tree") == review.get("source_tree")
    matched = matched and all(identity.get(key) == planning.get(key) for key in ("source_sha256", "website_sha256", "planner_sha256"))
    execution = execution if matched else {}
    result = []
    for page in plan.get("originals", []):
        key = str(page["source_page"])
        case_plan = plans.get(key, {})
        proof = execution.get("pages", {}).get(key) or execution.get("partial_pages", {}).get(key) or {}
        proof = proof if isinstance(proof, dict) else {}
        digest = hashlib.sha256(json.dumps(case_plan, sort_keys=True, ensure_ascii=True).encode()).hexdigest()
        bound = proof.get("plan_sha256") == digest and proof.get("source_sha256") == planning.get("source_sha256")
        cases = []
        for case in case_plan.get("cases", []):
            views = []
            for view in proof.get("views", []) if bound else []:
                if not isinstance(view, dict) or view.get("width") not in page.get("viewports", [390, 1440]):
                    continue
                for record in view.get("cases", []):
                    if case_result(record, case):
                        fields = ("status", "duration_ms", "completed_steps", "failed_step", "error")
                        views.append({"width": view["width"], **{field: record.get(field) for field in fields}})
            cases.append({"id": case["id"], "results": views})
        failure = execution.get("failures", {}).get(key)
        status = "PENDING"
        if key in execution.get("pages", {}) and bound:
            status = "PASSED"
        elif failure:
            status = "FAILED"
        elif (execution.get("current") or {}).get("page_index") == page["source_page"]:
            status = "RUNNING"
        issues = failure.get("issues", []) if failure else []
        messages = [str(issue.get("message") or issue.get("code")) for issue in issues]
        if failure and not messages:
            messages = [failure.get("message") or failure.get("code") or "Seitennachweis unvollständig"]
        result.append({"source_page": page["source_page"], "status": status, "cases": cases, "findings": messages})
    return result
