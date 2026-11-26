from copy import deepcopy
from datetime import UTC, datetime

from app.acceptance_report import acceptance_report, digest

phases = ("Erfassung", "Planung", "Umsetzung", "Prüfplan", "Prüfen")


def initial_pipeline():
    return {"policy": 1, "round": 1, "phase": 0, "status": "RUNNING", "rounds": [], "findings": [], "blocked_reason": None}


def pipeline_phase(progress, phase, identity=None):
    pipeline = deepcopy(progress.state.get("pipeline") or initial_pipeline())
    now = datetime.now(UTC).isoformat()
    if not pipeline["rounds"] or pipeline["rounds"][-1]["number"] != pipeline["round"]:
        records = {
            str(index): {"label": label, "status": "PENDING", "started_at": None, "finished_at": None, "reused": False}
            for index, label in enumerate(phases)
        }
        pipeline["rounds"].append({"number": pipeline["round"], "phases": records, "findings": pipeline["findings"], "started_at": now})
    records = pipeline["rounds"][-1]["phases"]
    current = records.get(str(pipeline["phase"]))
    if current and pipeline["phase"] != phase and current["status"] == "RUNNING":
        current.update(status="PASSED", finished_at=now)
    previous = records.get(str(phase), {})
    records[str(phase)] = {
        "label": phases[phase],
        "status": "RUNNING",
        "started_at": previous.get("started_at") or now,
        "finished_at": None,
        "identity": identity,
        "reused": previous.get("identity") == identity and identity is not None,
    }
    pipeline.update(phase=phase, status="RUNNING", blocked_reason=None)
    progress.save("PIPELINE_PHASE", pipeline=pipeline)


def next_pipeline_round(review, feedback):
    pipeline = deepcopy(review.get("pipeline") or initial_pipeline())
    issues = feedback.get("issues", [])
    problems = [
        {key: issue.get(key) for key in ("path", "code", "message", "width", "scene", "phase", "source_page", "check")} for issue in issues
    ] or feedback
    candidate = (feedback.get("unapplied_candidate") or {}).get("response_sha256") or review.get("response")
    signature = digest({"problems": problems, "candidate": candidate})
    repeated = pipeline.get("failure_signature") == signature
    if pipeline["rounds"]:
        previous = pipeline["rounds"][-1]
        report = acceptance_report(review)
        previous.update(checks=report["checks"], plan=report.get("plan"), findings=feedback, finished_at=datetime.now(UTC).isoformat())
        selected = previous["phases"].get(str(pipeline["phase"]))
        if selected:
            selected.update(status="FAILED", finished_at=previous["finished_at"])
    pipeline.update(
        round=pipeline["round"] if repeated else pipeline["round"] + 1,
        phase=pipeline["phase"] if repeated else 0,
        status="BLOCKED" if repeated else "RUNNING",
        findings=feedback,
        failure_signature=signature,
        blocked_reason="Dieselben Befunde bestehen nach der gezielten Korrektur unverändert fort." if repeated else None,
    )
    return pipeline


def complete_pipeline(review):
    pipeline = deepcopy(review.get("pipeline") or initial_pipeline())
    now = datetime.now(UTC).isoformat()
    if pipeline["rounds"]:
        report = acceptance_report(review)
        phase = pipeline["rounds"][-1]["phases"].get("4")
        if phase:
            phase.update(status="PASSED", finished_at=now)
        pipeline["rounds"][-1].update(finished_at=now, checks=report["checks"], plan=report.get("plan"), findings=[])
    pipeline.update(status="PASSED", blocked_reason=None, findings=[])
    return pipeline
