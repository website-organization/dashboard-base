from copy import deepcopy
from datetime import UTC, datetime

from app.acceptance_report import acceptance_report
from app.job_inspection_pages import inspection_pages
from app.website_pipeline_phases import legacy_phases, phase_label, phase_order

phases = legacy_phases


def initial_pipeline(policy=1):
    return {
        "policy": policy,
        "technical_cleanup_policy": 1,
        "round": 1,
        "phase": 5 if policy == 8 else 0,
        "status": "RUNNING",
        "rounds": [],
        "findings": [],
        "blocked_reason": None,
    }


def pipeline_phase(progress, phase, identity=None):
    policy = 1 if getattr(progress, "brief", {}).get("update_request_id") else 2
    pipeline = deepcopy(progress.state.get("pipeline") or initial_pipeline(policy))
    now = datetime.now(UTC).isoformat()
    if not pipeline["rounds"] or pipeline["rounds"][-1]["number"] != pipeline["round"]:
        records = {
            str(index): {
                "label": phase_label(pipeline, index),
                "status": "PENDING",
                "started_at": None,
                "finished_at": None,
                "reused": False,
                "previous_windows": progress.state.get("phase_time_history", {}).get(f"{pipeline['round']}:{index}", []),
            }
            for index in phase_order(pipeline)
        }
        pipeline["rounds"].append({"number": pipeline["round"], "phases": records, "findings": pipeline["findings"], "started_at": now})
    records = pipeline["rounds"][-1]["phases"]
    current = records.get(str(pipeline["phase"]))
    if current and pipeline["phase"] != phase and current["status"] == "RUNNING":
        current.update(status="BLOCKED", finished_at=now, reason="Schritt wurde ohne Abschluss verlassen")
    previous = records.get(str(phase), {})
    records[str(phase)] = {
        "label": phase_label(pipeline, phase),
        "status": "RUNNING",
        "started_at": previous.get("started_at") or now,
        "finished_at": None,
        "identity": identity,
        "reused": False,
        "actions": previous.get("actions", []),
        "previous_windows": previous.get("previous_windows", []),
        "retry_generation": previous.get("retry_generation", 0),
    }
    pipeline.update(phase=phase, status="RUNNING", blocked_reason=None)
    progress.save("PIPELINE_PHASE", pipeline=pipeline)


def next_pipeline_round(review, feedback):
    pipeline = deepcopy(review.get("pipeline") or initial_pipeline())
    if pipeline["rounds"]:
        previous = pipeline["rounds"][-1]
        report = acceptance_report(review)
        previous.update(checks=report["checks"], plan=report.get("plan"), findings=feedback, finished_at=datetime.now(UTC).isoformat())
        previous["inspection_pages"] = inspection_pages(review)
        selected = previous["phases"].get(str(pipeline["phase"]))
        if selected:
            selected.update(status="FAILED", finished_at=previous["finished_at"])
    pipeline.update(
        round=pipeline["round"] + 1,
        phase=0,
        status="RUNNING",
        findings=feedback,
        blocked_reason=None,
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
        pipeline["rounds"][-1]["inspection_pages"] = inspection_pages(review)
    pipeline.update(status="PASSED", blocked_reason=None, findings=[])
    return pipeline
