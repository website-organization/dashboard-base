import re
from datetime import UTC, datetime

from app.build_progress import check_job_lease
from app.build_steps import updated_build_steps
from app.database import database
from app.function_case_protocol import validate_function_plan
from app.function_planning_state import function_planner_identity
from app.rebuild_source_projection import planned_original_source
from app.source_function_inventory import source_function_inventory
from app.source_function_plan import function_instructions
from app.source_function_review import completed_original_links
from app.source_image_information import source_information_ready


def function_execution_context(build, publication):
    review, planning = build.review or {}, (build.review or {}).get("function_planning")
    if type(review.get("source_function_policy")) is not int or review["source_function_policy"] != 1:
        raise ValueError("Automatische Originalfunktionsprüfung besitzt keine gültige Prüfversion")
    if not source_information_ready(review):
        raise ValueError("Original-Bildinformationen besitzen noch keinen aktuellen unabhängigen Nachweis")
    if not isinstance(planning, dict) or planning.get("complete") is not True:
        raise ValueError("Unabhängige Originalfunktionsplanung ist noch nicht vollständig")
    if type(planning.get("policy")) is not int or planning["policy"] != 1:
        raise ValueError("Unabhängige Originalfunktionsplanung besitzt keine gültige Prüfversion")
    inventory = source_function_inventory(planned_original_source(review))
    if not inventory["capture_complete"]:
        raise ValueError("Originalfunktionen einschließlich eingebetteter Inhalte sind noch nicht vollständig erfasst")
    planner = function_planner_identity(review, function_instructions)
    if planning.get("source_sha256") != inventory["source_sha256"] or planning.get("planner_sha256") != planner:
        raise ValueError("Originalfunktionen benötigen eine aktuelle unabhängige Prüfplanung")
    if not isinstance(planning.get("website_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", planning["website_sha256"]):
        raise ValueError("Eindeutige Prüfsumme der Website-Dateien fehlt")
    if review.get("source_tree") != publication.get("source_tree"):
        raise ValueError("Automatische Originalfunktionsprüfung gehört nicht zur veröffentlichten Website")
    plans = planning.get("pages")
    if not isinstance(plans, dict) or set(plans) != {str(page["source_page"]) for page in inventory["pages"]}:
        raise ValueError("Unabhängige Originalfunktionsplanung enthält fehlende oder fremde Seiten")
    issues = {}
    for page in inventory["pages"]:
        plan = validate_function_plan(plans[str(page["source_page"])], {"pages": [page]})
        unresolved = [entry["id"] for entry in plan["capabilities"] if entry["status"] == "UNSUPPORTED"]
        if unresolved:
            issues[str(page["source_page"])] = {"path": page["path"], "code": "unsupported-function", "capabilities": unresolved}
    identity = {
        "build_id": build.id,
        **{name: publication[name] for name in ["commit", "sequence", "source_tree"]},
        **{name: planning[name] for name in ["source_sha256", "website_sha256", "planner_sha256"]},
    }
    saved = review.get("function_execution", {})
    execution = dict(saved) if saved.get("identity") == identity else {"identity": identity, "pages": {}, "current": None, "attempts": {}}
    execution["pages"] = dict(execution["pages"])
    execution["attempts"] = dict(execution.get("attempts", {}))
    execution["failures"] = {**execution.get("failures", {}), **issues}
    current = execution.get("current")
    if current is not None:
        fields = {"id", "page_index", "expires_at", "payload_sha256"}
        if not isinstance(current, dict) or set(current) != fields:
            raise ValueError("Aktiver Originalfunktionsauftrag besitzt keine eindeutigen Metadaten")
        if not isinstance(current["id"], str) or not re.fullmatch(r"[a-f0-9]{32}", current["id"]):
            raise ValueError("Aktiver Originalfunktionsauftrag besitzt keine eigene gültige Kennung")
        if type(current["page_index"]) is not int or not 0 <= current["page_index"] < len(inventory["pages"]):
            raise ValueError("Aktiver Originalfunktionsauftrag gehört nicht zu einer eigenen Originalseite")
        if not isinstance(current["payload_sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", current["payload_sha256"]):
            raise ValueError("Aktiver Originalfunktionsauftrag besitzt keine gültige Programmprüfsumme")
    return inventory, plans, execution


def save_function_execution(build, execution, proof=None):
    check_job_lease(lock=True)
    review = {**build.review, "function_execution": execution, **({"source_functions": proof} if proof else {})}
    if proof:
        publication = {name: execution["identity"][name] for name in ["commit", "sequence", "source_tree"]}
        review["checks"] = completed_original_links(review, proof, build.id, publication)
    stage = "FUNCTIONS_VERIFIED" if proof else "SOURCE_FUNCTIONS"
    review["build_steps"] = updated_build_steps(review, stage, datetime.now(UTC).isoformat())
    build.review = review
    database.session.commit()
