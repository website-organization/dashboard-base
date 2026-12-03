from copy import deepcopy

from app.source_function_inventory import inventory_digest


def planning_finding_record(finding, number, name):
    identity = {"round": number, **finding}
    if finding.get("element_ids"):
        identity = {"round": number, "reported_by": name, "owner": finding["owner"], "page_id": finding.get("page_id")}
        if finding.get("source_finding_id"):
            identity["source_finding_id"] = finding["source_finding_id"]
        else:
            identity.update(kind=finding["kind"], element_ids=sorted(finding["element_ids"]))
    return {**finding, "round": number, "reported_by": name, "id": inventory_digest(identity)}


def merge_planning_finding(previous, current):
    result = {**previous}
    if previous.get("element_ids") or current.get("element_ids"):
        result["element_ids"] = sorted(set(previous.get("element_ids", [])) | set(current.get("element_ids", [])))
    if current.get("status") == "OPEN":
        result.update(status="OPEN", reason=current["reason"], evidence=current.get("evidence"), next_action=current["next_action"])
    return result


def record_planning_findings(progress, name, findings):
    number = progress.state["pipeline"]["round"]
    existing = deepcopy(progress.state.get("website_planning_findings", []))
    for finding in findings:
        entry = planning_finding_record(finding, number, name)
        index = next((index for index, known in enumerate(existing) if known["id"] == entry["id"]), None)
        if index is None:
            existing.append(entry)
        else:
            existing[index] = merge_planning_finding(existing[index], entry)
    phase = {"DESIGN": 5, "MAPPING": 6, "PAGE_PLANS": 1}[name]
    own = [entry for entry in existing if entry["round"] == number and entry["reported_by"] == name]
    feedback = [
        {
            "phase": phase,
            "action": "planning_finding_" + finding["id"],
            "feedback": {"step": name, "issues": [{"path": finding["page_id"] or "Website", "code": "planning-contradiction", **finding}]},
            "external": False,
        }
        for finding in own
    ]
    previous = [
        entry for entry in progress.state.get("round_findings", []) if entry["phase"] != phase or not entry["action"].startswith("planning_finding_")
    ]
    progress.save(
        "WEBSITE_PLANNING_FINDINGS", website_planning_findings=existing, round_findings=previous + [item for item in feedback if item not in previous]
    )
