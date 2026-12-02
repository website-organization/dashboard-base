from copy import deepcopy
from datetime import datetime

from sqlalchemy import select

from app.database import database
from app.models import WebsiteBuild
from app.technical_cleanup_records import cleanup_actions


def record_cleanup_control(job, action, now):
    payload = job.payload or {}
    if job.kind in {"BUILD", "PREVIEW"} and type(payload.get("build_id")) is int:
        build = database.session.get(WebsiteBuild, payload["build_id"])
    elif job.kind == "UPDATE" and type(payload.get("update_request_id")) is int:
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == payload["update_request_id"]))
    else:
        return
    review = deepcopy(build.review or {}) if build else {}
    state = review.get("technical_cleanup", {})
    if state.get("owner_job_id") != job.id:
        return
    if action == "resume":
        pause = next((entry for entry in reversed(state.get("manual_pauses", [])) if not entry.get("finished_at")), None)
        if pause:
            pause["finished_at"] = now.isoformat()
            state.update(updated_at=now.isoformat(), reason="Wartet auf Wiederaufnahme durch den Worker.")
            review["pipeline"]["rounds"][-1]["phases"]["7"]["reason"] = state["reason"]
            build.review = review
        return
    if state.get("lease_token") != job.lease_token:
        return
    if state.get("nodes", {}).get("0:phase", {}).get("status") != "RUNNING":
        return
    observed = datetime.fromisoformat(state["observed_at"])
    live = job.status == "RUNNING" and job.lease_until and job.lease_until > now and 0 <= (now - observed).total_seconds() <= 3
    for node in state["nodes"].values():
        for activity in node.get("activities", []):
            if not activity.get("finished_at"):
                end = now.isoformat() if live else activity["observed_at"]
                activity.update(finished_at=end, observed_at=end)
    state.update(updated_at=now.isoformat(), reason="Manuell pausiert.")
    state.setdefault("manual_pauses", []).append({"started_at": now.isoformat(), "job_id": job.id})
    record = review["pipeline"]["rounds"][-1]["phases"]["7"]
    record.update(status="BLOCKED", reason=state["reason"], actions=cleanup_actions(state))
    build.review = review
