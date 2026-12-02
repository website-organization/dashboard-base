from copy import deepcopy
from datetime import UTC, datetime

from app.agent_assessment import assess_source_functions
from app.source_function_inventory import inventory_digest
from app.website_planning_corrections import latest_corrections, resolved_planning_findings
from app.website_planning_validation import validate_schema


def stage_identity(progress, inputs):
    return inventory_digest({"policy": 1, "round": progress.state["pipeline"]["round"], "inputs": inputs})


def planning_corrections(state, owner):
    number = state.get("pipeline", {}).get("round", 1)
    prior = state.get("website_planning", {}).get(owner, {})
    if prior.get("round") == number:
        return deepcopy(prior.get("correction_inputs", []))
    return latest_corrections(state, owner, number)


def save_stage(progress, name, stage, **values):
    stages = deepcopy(progress.state.get("website_planning", {}))
    stage = {**stage, **values, "updated_at": datetime.now(UTC).isoformat()}
    stages[name] = stage
    progress.save("WEBSITE_" + name, website_planning=stages)
    return stage


def begin_stage(progress, name, inputs):
    digest = stage_identity(progress, inputs)
    prior = deepcopy(progress.state.get("website_planning", {}).get(name, {}))
    number = progress.state["pipeline"]["round"]
    if prior.get("round") == number:
        if prior.get("input_sha256") != digest:
            raise ValueError("Planungseingaben wurden innerhalb derselben Schleife verändert: " + name)
        if prior.get("status") == "FAILED":
            raise ValueError("Fehlgeschlagene Planungsphase wird erst in der nächsten Schleife korrigiert: " + name)
        return prior
    return save_stage(
        progress,
        name,
        {
            "round": number,
            "input_sha256": digest,
            "correction_inputs": deepcopy(inputs.get("previous_findings", [])),
            "status": "RUNNING",
            "started_at": datetime.now(UTC).isoformat(),
            "data": {},
        },
    )


def planning_response(progress, instructions, schema, context):
    progress.verify()
    value = assess_source_functions({"instructions": instructions, **context}, schema, document_input=True)
    progress.verify()
    validate_schema(value, schema)
    corrections = []
    for correction in value.get("corrections", []):
        previous = {finding["id"]: finding for finding in context.get("previous_findings", [])}
        reference = correction["reference"]
        if correction["finding_id"] not in previous or not reference.startswith("/") or reference.split("/")[1] in {"corrections", "findings"}:
            raise ValueError("Befundkorrektur benötigt eine zuständige frühere Position und konkrete Planstelle")
        target_page = context.get("target_page")
        if target_page and previous[correction["finding_id"]].get("page_id") not in {None, target_page["id"]}:
            raise ValueError("Befundkorrektur muss im zugehörigen Seitenplan beziehungsweise Mapping der betroffenen Zielseite liegen")
        target = value
        try:
            for key in correction["reference"][1:].split("/"):
                key = key.replace("~1", "/").replace("~0", "~")
                target = target[int(key)] if isinstance(target, list) and key.isdigit() else target[key]
        except (IndexError, KeyError, TypeError) as error:
            raise ValueError("Befundkorrektur verweist auf keine vorhandene Planstelle") from error
        if not target:
            raise ValueError("Befundkorrektur verweist auf eine leere Planstelle")
        corrections.append({**correction, "evidence": deepcopy(target)})
    value["corrections"] = corrections
    return value


def record_planning_findings(progress, name, findings):
    number = progress.state["pipeline"]["round"]
    existing = deepcopy(progress.state.get("website_planning_findings", []))
    for finding in findings:
        entry = {**finding, "round": number, "reported_by": name, "id": inventory_digest({"round": number, **finding})}
        if not any(known["id"] == entry["id"] for known in existing):
            existing.append(entry)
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
    previous = progress.state.get("round_findings", [])
    progress.save(
        "WEBSITE_PLANNING_FINDINGS", website_planning_findings=existing, round_findings=previous + [item for item in feedback if item not in previous]
    )


def finish_stage(progress, name, stage, data):
    record_planning_findings(progress, name, data.get("findings", []))
    findings, pending = resolved_planning_findings(progress.state, name, stage, data)
    number = progress.state["pipeline"]["round"]
    progress.save("WEBSITE_PLANNING_FINDINGS", website_planning_findings=findings)
    record_planning_findings(progress, name, pending)
    findings = progress.state["website_planning_findings"]
    data = {**data, "findings": [finding for finding in findings if finding["round"] == number and finding["reported_by"] == name]}
    return save_stage(
        progress, name, stage, data=data, data_sha256=inventory_digest(data), status="COMPLETED", finished_at=datetime.now(UTC).isoformat()
    )


def require_stage(progress, name):
    stage = progress.state.get("website_planning", {}).get(name, {})
    if stage.get("round") != progress.state["pipeline"]["round"] or stage.get("status") != "COMPLETED":
        raise ValueError("Aktuelle abgeschlossene Planungsphase fehlt: " + name)
    if stage.get("data_sha256") != inventory_digest(stage["data"]):
        raise ValueError("Abgeschlossener Planungsstand wurde verändert: " + name)
    return deepcopy(stage["data"])


def fail_planning_stage(progress, name, error):
    stage = progress.state.get("website_planning", {}).get(name, {})
    if stage.get("round") != progress.state["pipeline"]["round"]:
        stage = {"round": progress.state["pipeline"]["round"], "data": {}, "status": "FAILED"}
    page_id = stage.get("current_page")
    finding = {
        "owner": name,
        "page_id": page_id,
        "subject": name,
        "reason": str(error),
        "next_action": "Den konkreten Phasenbefund anhand der vollständigen Eingaben in der nächsten Schleife korrigieren.",
    }
    record_planning_findings(progress, name, [finding])
    save_stage(progress, name, stage, status="FAILED", error=str(error))
