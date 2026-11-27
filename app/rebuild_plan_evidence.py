import hashlib

from flask import abort
from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.source_function_inventory import inventory_digest


def recorded_scope_plan(build, state, key):
    expected = state.get("pages", {}).get(key)
    if expected is None:
        return None
    index = -1 if key == "global" else int(key)
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(
            WebsiteRebuildPlan.build_id == build.id,
            WebsiteRebuildPlan.page_index == index,
            WebsiteRebuildPlan.input_sha256 == expected["input_sha256"],
        )
    )
    if row is None or row.record_sha256 != expected["record_sha256"] or inventory_digest(row.record) != expected["record_sha256"]:
        abort(409, "Gesicherter Nachbauplan fehlt oder wurde nach seiner Prüfung verändert")
    if row.record["status"] != expected["status"] or row.record["plan"]["page_index"] != (None if index == -1 else index):
        abort(409, "Gesicherter Nachbauplan gehört zu einem anderen Originalbereich")
    return row.record


def rebuild_plan_evidence(build, page_index):
    review = build.review or {}
    state = review.get("rebuild_plan", {})
    if not state:
        return None
    if state.get("source_sha256") != inventory_digest(review["source"]):
        abort(409, "Nachbauplan gehört zu einem anderen Originalbestand")
    if state.get("original_catalogue_sha256") != review.get("original_catalogue", {}).get("sha256"):
        abort(409, "Nachbauplan gehört zu einem anderen Originalpositionsbestand")
    if state.get("original_audit_sha256") != inventory_digest(review.get("original_audit")):
        abort(409, "Nachbauplan gehört zu anderen Originalbrowser-Nachweisen")
    overall = state.get("status")
    if overall not in {"PLANNING", "PLANNED", "BLOCKED", "APPROVED", "INVALID"}:
        abort(409, "Gesicherter Nachbauplan besitzt keinen bekannten Bearbeitungsstand")
    page, shared = recorded_scope_plan(build, state, str(page_index)), recorded_scope_plan(build, state, "global")
    plan = page["plan"] if page else {}
    blockers = [entry for record in [page, shared] if record for entry in record["blockers"]]
    failures = state.get("failed_attempts", {})
    failure = failures.get(str(page_index)) or failures.get("global") or state.get("failed_attempt")
    if isinstance(failure, dict) and set(failure) == {"validation_error"}:
        failure = {
            **failure,
            "page_index": page_index if failures.get(str(page_index)) is failure else None,
            "source_sha256": state["source_sha256"],
            "candidate_json": "null",
            "candidate_sha256": hashlib.sha256(b"null").hexdigest(),
            "phase": "planning",
        }
    if failure and failure["page_index"] not in {None, page_index}:
        failure = None
    if failure:
        if failure["source_sha256"] != state["source_sha256"]:
            abort(409, "Abgewiesener Nachbauvorschlag gehört zu einem anderen Originalbestand")
        if hashlib.sha256(failure["candidate_json"].encode()).hexdigest() != failure["candidate_sha256"]:
            abort(409, "Abgewiesener Nachbauvorschlag wurde nach seiner Sicherung verändert")
        blockers.append(
            {"subject": "invalid_proposal", "reason": failure["validation_error"], "next_action": "Benannte Originalentscheidungen korrigieren."}
        )
    return {
        "scope_status": "BLOCKED" if failure and failure["page_index"] == page_index else page["status"] if page else "PENDING",
        "overall_status": overall,
        "overview": plan.get("overview"),
        "layout": plan.get("layout"),
        "improvements": plan.get("improvements", []),
        "blockers": list({(entry["subject"], entry["reason"]): entry for entry in blockers}.values()),
        "record": {"page": page, "global": shared, "failed_attempt": failure},
    }
