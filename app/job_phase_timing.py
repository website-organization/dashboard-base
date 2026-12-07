from sqlalchemy import select

from app.database import database
from app.job_compact_review import job_review
from app.models import JobReport
from app.technical_cleanup_records import public_cleanup_phase
from app.website_pipeline_phases import phase_order


def phase_timing_windows(build):
    if build is None:
        return None
    review = job_review(build)
    pipeline = review.get("pipeline")
    if pipeline is None:
        pipeline = database.session.scalar(select(JobReport.report).where(JobReport.build_id == build.id))
    if pipeline is None:
        return None
    result = []
    for iteration in pipeline.get("rounds", []):
        if pipeline.get("policy", 1) >= 5 and iteration["number"] != pipeline.get("round"):
            continue
        for key, phase in iteration.get("phases", {}).items():
            if pipeline.get("policy", 1) >= 5 and int(key) not in phase_order(pipeline):
                continue
            cleanup = review.get("technical_cleanup", {})
            if key == "7" and cleanup.get("outer_round") == iteration["number"]:
                phase = public_cleanup_phase(phase, cleanup)
            window = {name: phase.get(name) for name in ("started_at", "finished_at", "retry_generation")}
            window.update(round=iteration["number"], phase=int(key), previous_windows=phase.get("previous_windows", []))
            if key == "7":
                actions = phase.get("actions", [])
                window["activities"] = (
                    [
                        {name: action.get(name) for name in ("name", "status", "started_at", "finished_at", "reused")}
                        for action in actions
                        if action["name"].startswith("technical:0:phase:active:")
                    ]
                    if any(action["name"] == "technical:0:phase" for action in actions)
                    else None
                )
            result.append({name: value for name, value in window.items() if name != "retry_generation" or value is not None})
    return result
