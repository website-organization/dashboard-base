import json
from copy import deepcopy
from datetime import UTC, datetime

from flask import g

from app.database import database
from app.models import Job
from app.technical_cleanup_diagnostics import tool_diagnostics


def cleanup_actions(state, live=False):
    result = []
    if state.get("previous_findings"):
        result.append(
            {
                "name": "technical:previous-findings",
                "status": "COMPLETED",
                "reused": False,
                "started_at": None,
                "finished_at": None,
                "reason": json.dumps(state["previous_findings"], ensure_ascii=False),
            }
        )
    for key, node in state.get("nodes", {}).items():
        status = node["status"]
        if status == "RUNNING" and not live:
            status = "BLOCKED"
        result.append(
            {
                "name": "technical:" + key,
                "status": status,
                "started_at": node.get("started_at"),
                "finished_at": node.get("finished_at"),
                "reused": False,
                "reason": tool_diagnostics(node["data"]) if ":check:" in key and node.get("data") else node.get("reason"),
            }
        )
        for index, activity in enumerate(node.get("activities", []), 1):
            running = activity.get("finished_at") is None and activity.get("owner") == state.get("owner") and live
            result.append(
                {
                    "name": "technical:" + key + ":active:" + str(index),
                    "status": "RUNNING" if running else "COMPLETED",
                    "started_at": activity["started_at"],
                    "finished_at": activity.get("finished_at") or activity["observed_at"],
                    "reused": False,
                    "reason": None,
                }
            )
    return result


def cleanup_is_live(state):
    identifier = state.get("owner_job_id")
    job = database.session.get(Job, identifier) if identifier else None
    now = datetime.now(UTC)
    observed = datetime.fromisoformat(state["observed_at"]) if state.get("observed_at") else None
    return bool(
        job
        and job.status == "RUNNING"
        and not job.paused
        and job.lease_until
        and job.lease_until > now
        and job.lease_token == state.get("lease_token")
        and observed
        and observed <= now < job.lease_until
    )


def public_cleanup_phase(phase, state):
    result = deepcopy(phase)
    live = cleanup_is_live(state)
    result["actions"] = cleanup_actions(state, live)
    if result["status"] == "RUNNING" and not live:
        result["status"] = "BLOCKED"
        result["reason"] = state.get("reason") or "Technische Bereinigung ist unterbrochen oder pausiert."
    return result


def cleanup_owner():
    envelope = g.get("job_envelope") or {}
    return {"owner_job_id": envelope.get("id"), "lease_token": envelope.get("token")}
