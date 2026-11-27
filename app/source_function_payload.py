from app.database import database
from app.function_contracts import frozen_function_payload


def source_function_payload(build, inventory, plan, page):
    payload = frozen_function_payload(build.review, plan, page)
    if payload["source_sha256"] != inventory["source_sha256"]:
        raise ValueError("Eingefrorener Prüfvertrag gehört zu einer anderen Originalerfassung")
    issues = build.review["function_contracts"][str(page["source_page"])]["issues"]
    execution = dict(build.review["function_execution"])
    findings = dict(execution.get("contract_findings", {}))
    findings[str(page["source_page"])] = issues
    execution["contract_findings"] = findings
    build.review = {**build.review, "function_execution": execution}
    database.session.commit()
    reused = execution.get("reused_views", {}).get(str(page["source_page"]), [])
    cases = execution.get("reused_cases", {}).get(str(page["source_page"]), {})
    if cases:
        payload["reused_cases"] = cases
    if reused:
        payload["reused_widths"] = sorted(view["width"] for view in reused)
    return payload
