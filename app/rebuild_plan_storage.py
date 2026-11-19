from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.rebuild_plan_blockers import rebuild_review_blockers, rebuild_scope_blockers, validate_rebuild_review
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_function_inventory import inventory_digest


def rebuild_record(plan, context, review=None):
    proposal = validate_rebuild_plan(plan, context)
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    proposal["overridden_positions"] = {entry["id"]: items[entry["id"]] for entry in plan["overrides"]}
    proposal["source_findings"] = {entry["id"]: items[entry["id"]] for entry in plan["findings"]}
    blockers = rebuild_scope_blockers(proposal, context)
    if review is not None:
        validate_rebuild_review(review)
        blockers.extend(rebuild_review_blockers(review))
    return {
        **proposal,
        "policy": 1,
        "review": review,
        "blockers": blockers,
        "status": "PROPOSED" if review is None else "BLOCKED" if blockers else "READY",
    }


def rebuild_record_summary(record, context):
    return {
        "input_sha256": record["input_sha256"],
        "record_sha256": inventory_digest(record),
        "status": record["status"],
        "positions": context["required_positions"],
        "occurrences": context["required_occurrences"],
        "blockers": len(record["blockers"]),
        "first_blockers": record["blockers"][:3],
    }


def load_rebuild_record(build_id, context, expected=None):
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(WebsiteRebuildPlan.build_id == build_id, WebsiteRebuildPlan.input_sha256 == inventory_digest(context))
    )
    if row is None:
        if expected is not None:
            raise ValueError("Gesicherter Nachbauplan des beauftragten Originalbereichs fehlt")
        return None
    if row.page_index != (-1 if context["page_index"] is None else context["page_index"]) or inventory_digest(row.record) != row.record_sha256:
        raise ValueError("Gesicherter Nachbauplan wurde nach seiner Erstellung verändert")
    record = rebuild_record(row.record["plan"], context, row.record["review"])
    if row.record != record or expected is not None and rebuild_record_summary(record, context) != expected:
        raise ValueError("Gesicherter Nachbauplan stimmt nicht mit seinen vollständigen geprüften Eingaben überein")
    return record


def store_rebuild_record(progress, context, record):
    progress.verify(lock=True)
    if rebuild_record(record["plan"], context, record["review"]) != record:
        raise ValueError("Nachbauplan darf nur mit vollständig validierter Entscheidung und unabhängiger Prüfung gesichert werden")
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(WebsiteRebuildPlan.build_id == progress.build_id, WebsiteRebuildPlan.input_sha256 == record["input_sha256"])
    )
    if row is None:
        row = WebsiteRebuildPlan(
            build_id=progress.build_id, page_index=-1 if context["page_index"] is None else context["page_index"], input_sha256=record["input_sha256"]
        )
        database.session.add(row)
    else:
        if inventory_digest(row.record) != row.record_sha256 or row.record["plan_sha256"] != record["plan_sha256"]:
            raise ValueError("Ein bereits gesicherter Nachbauvorschlag darf nicht unbemerkt ersetzt werden")
        if row.record["review"] is not None and row.record != record:
            raise ValueError("Eine abgeschlossene unabhängige Nachbauplanprüfung darf nicht unbemerkt ersetzt werden")
    row.record, row.record_sha256 = record, inventory_digest(record)
    database.session.flush()
    return rebuild_record_summary(record, context)
