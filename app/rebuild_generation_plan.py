from sqlalchemy import select

from app.database import database
from app.models import WebsiteRebuildPlan
from app.source_function_inventory import inventory_digest


def rebuild_generation_plan(review, page_index):
    state = review.get("rebuild_plan", {})
    if not state.get("pages"):
        raise ValueError("Generierung benötigt einen gespeicherten Nachbauplan")
    expected = state.get("pages", {}).get("global" if page_index is None else str(page_index))
    if not isinstance(expected, dict) or state.get("source_sha256") != inventory_digest(review["source"]):
        raise ValueError("Generierung benötigt den aktuellen freigegebenen Nachbauplan ihrer Originalseite")
    row = database.session.scalar(
        select(WebsiteRebuildPlan).where(
            WebsiteRebuildPlan.build_id == state["build_id"],
            WebsiteRebuildPlan.page_index == (-1 if page_index is None else page_index),
            WebsiteRebuildPlan.input_sha256 == expected["input_sha256"],
        )
    )
    if row is None or inventory_digest(row.record) != expected["record_sha256"] or row.record_sha256 != expected["record_sha256"]:
        raise ValueError("Gesicherter Nachbauplan der Generierungsseite fehlt oder wurde verändert")
    if row.record["status"] not in {"READY", "PLANNED"} or row.record["plan"]["page_index"] != page_index:
        raise ValueError("Generierungsseite besitzt keinen vollständigen gesicherten Nachbauplan")
    fields = ["plan", "overridden_positions", "source_findings", "blockers"]
    if "panorama_loading_localizations" in row.record:
        fields.append("panorama_loading_localizations")
    return {key: row.record[key] for key in fields}
