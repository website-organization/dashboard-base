from copy import deepcopy

from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.rebuild_plan_blockers import rebuild_review_blockers, rebuild_scope_blockers, validate_rebuild_review
from app.rebuild_plan_protocol import validate_rebuild_plan
from app.rebuild_word_history import has_new_review_evidence, previous_original_word_blockers
from app.source_function_inventory import inventory_digest


def rebuild_record(plan, context, review=None, previous_attempts=(), *, planning_only=False, planning_policy=2):
    if planning_only and (review is not None or previous_attempts):
        raise ValueError("Reine Nachbauplanung enthält keine unabhängige Freigabe oder Planprüfschleife")
    if not isinstance(previous_attempts, (list, tuple)) or len(previous_attempts) > 1:
        raise ValueError("Eine Planüberarbeitung benötigt ihren eindeutigen unmittelbaren Vorgänger")
    for previous in previous_attempts:
        if not isinstance(previous, dict) or previous.get("status") != "BLOCKED":
            raise ValueError("Planüberarbeitung benötigt den unveränderten gesperrten ersten Versuch")
        if previous.get("previous_attempts") and not has_new_review_evidence(previous, context):
            raise ValueError("Weitere Planüberarbeitung benötigt einen neuen unabhängigen Prüfbefund")
        if validated_rebuild_record(previous, context) != previous:
            raise ValueError("Planüberarbeitung benötigt den unveränderten gesperrten ersten Versuch")
    proposal = validate_rebuild_plan(plan, context)
    items = {item["id"]: item for group in context["groups"] for item in group["items"]}
    proposal["overridden_positions"] = {entry["id"]: items[entry["id"]] for entry in plan["overrides"]}
    proposal["source_findings"] = {entry["id"]: items[entry["id"]] for entry in plan["findings"]}
    blockers = list(plan["blockers"]) if planning_only and planning_policy >= 2 else rebuild_scope_blockers(proposal, context)
    if review is not None:
        validate_rebuild_review(review)
        blockers.extend(rebuild_review_blockers(review))
        blockers.extend(item for item in previous_original_word_blockers(context, plan, previous_attempts) if item not in blockers)
    return {
        **proposal,
        "policy": 1,
        "review": review,
        "blockers": blockers,
        "status": "PLANNED" if planning_only else "PROPOSED" if review is None else "BLOCKED" if blockers else "READY",
        **({"planning_only": True} if planning_only else {}),
        **({"planning_policy": planning_policy} if planning_only and planning_policy >= 2 else {}),
        **(
            {"panorama_loading_localizations": deepcopy(context["panorama_loading_localizations"])}
            if context.get("panorama_loading_localizations")
            else {}
        ),
        **({"previous_attempts": list(previous_attempts)} if previous_attempts else {}),
    }


def validated_rebuild_record(record, context):
    return rebuild_record(
        record["plan"],
        context,
        record["review"],
        record.get("previous_attempts", ()),
        planning_only=record.get("planning_only", False),
        planning_policy=record.get("planning_policy", 1),
    )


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
        refinement = row.record["status"] == "BLOCKED" and record.get("previous_attempts") == [row.record] and record["review"] is None
        if not refinement and (
            row.record["plan_sha256"] != record["plan_sha256"] or row.record.get("previous_attempts", []) != record.get("previous_attempts", [])
        ):
            raise ValueError("Ein bereits gesicherter Nachbauvorschlag darf nicht unbemerkt ersetzt werden")
        if not refinement and row.record["review"] is not None and row.record != record:
            raise ValueError("Eine abgeschlossene unabhängige Nachbauplanprüfung darf nicht unbemerkt ersetzt werden")
    row.record, row.record_sha256 = record, inventory_digest(record)
    database.session.flush()
    return rebuild_record_summary(record, context)
