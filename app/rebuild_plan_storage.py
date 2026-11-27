from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_function_inventory import inventory_digest


def rebuild_record(plan, context):
    proposal = validate_rebuild_plan(plan, context)
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    return {
        **proposal,
        "overridden_positions": {entry["id"]: items[entry["id"]] for entry in plan["overrides"]},
        "source_findings": {entry["id"]: items[entry["id"]] for entry in plan["findings"]},
        "policy": 1,
        "review": None,
        "blockers": list(plan["blockers"]),
        "status": "PLANNED",
        "planning_only": True,
        "planning_policy": 2,
        **(
            {"panorama_loading_localizations": deepcopy(context["panorama_loading_localizations"])}
            if context.get("panorama_loading_localizations")
            else {}
        ),
    }


def validated_rebuild_record(record, context):
    current = rebuild_record(record["plan"], context)
    if record.get("planning_only") is True and record.get("planning_policy") == 2:
        return current
    metadata = {"policy", "review", "blockers", "status", "planning_only", "planning_policy"}
    return {**record, **{key: value for key, value in current.items() if key not in metadata}}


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
    record = validated_rebuild_record(row.record, context)
    if row.record != record or expected is not None and rebuild_record_summary(record, context) != expected:
        raise ValueError("Gesicherter Nachbauplan stimmt nicht mit seinen vollständigen geprüften Eingaben überein")
    return record


def store_rebuild_record(progress, context, record):
    progress.verify(lock=True)
    if validated_rebuild_record(record, context) != record:
        raise ValueError("Nachbauplan darf nur mit unveränderter strukturierter Entscheidung gesichert werden")
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(WebsiteRebuildPlan.build_id == progress.build_id, WebsiteRebuildPlan.input_sha256 == record["input_sha256"])
    )
    if row is None:
        row = WebsiteRebuildPlan(
            build_id=progress.build_id, page_index=-1 if context["page_index"] is None else context["page_index"], input_sha256=record["input_sha256"]
        )
        database.session.add(row)
    else:
        if inventory_digest(row.record) != row.record_sha256 or validated_rebuild_record(row.record, context) != row.record:
            raise ValueError("Bereits gesicherter Nachbauplan wurde verändert")
        if row.record != record:
            raise ValueError("Ein bereits gesicherter Nachbauplan darf nicht unbemerkt ersetzt werden")
    row.record, row.record_sha256 = record, inventory_digest(record)
    database.session.flush()
    return rebuild_record_summary(record, context)
