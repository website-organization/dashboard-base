from copy import deepcopy

from app.source_function_inventory import inventory_digest


def finding_scope(finding):
    return finding["owner"], finding.get("page_id"), finding["subject"], finding["reason"], finding["next_action"]


def latest_corrections(state, owner, number):
    latest = {}
    findings = list(state.get("website_planning_findings", []))
    known = {finding["id"] for finding in findings}
    for issue in (state.get("feedback") or {}).get("issues", []):
        if issue.get("owner") != owner or issue.get("id") in known or issue.get("status") == "DOCUMENTED":
            continue
        findings.append(
            {
                "id": issue.get("id") or inventory_digest(issue),
                "owner": owner,
                "round": number - 1,
                "page_id": issue.get("page_id"),
                "subject": issue.get("subject") or issue.get("code") or "Planungsbefund",
                "reason": issue.get("reason") or issue.get("message") or "Konkrete Planungsgrundlage widersprüchlich",
                "next_action": issue.get("next_action") or "Den dokumentierten Befund in der zuständigen Phase korrigieren.",
            }
        )
    for finding in findings:
        if finding["round"] < number and finding["owner"] == owner and not finding.get("resolved_in_round") and finding.get("status") != "DOCUMENTED":
            key = finding_scope(finding)
            if key not in latest or finding["round"] >= latest[key]["round"]:
                latest[key] = finding
    return list(latest.values())


def resolved_planning_findings(state, name, stage, data):
    number = state["pipeline"]["round"]
    findings = deepcopy(state.get("website_planning_findings", []))
    corrections = {entry["finding_id"]: entry for entry in data.get("corrections", [])}
    resolved = {finding_scope(finding): corrections[finding["id"]] for finding in stage.get("correction_inputs", []) if finding["id"] in corrections}
    for finding in findings:
        if finding["owner"] == name and finding["round"] < number and finding_scope(finding) in resolved:
            finding.update(resolved_in_round=number, resolution=resolved[finding_scope(finding)])
    pending = [
        {key: finding[key] for key in ("owner", "page_id", "subject", "reason", "next_action")}
        for finding in stage.get("correction_inputs", [])
        if finding_scope(finding) not in resolved
    ]
    return findings, pending
