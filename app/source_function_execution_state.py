import re
from datetime import UTC, datetime

from app.build_progress import check_job_lease
from app.build_steps import updated_build_steps
from app.database import database
from app.function_case_dependencies import case_execution_fingerprint
from app.function_case_protocol import validate_function_plan
from app.function_inventory import function_inventory
from app.function_page_reuse import page_execution_fingerprint, reusable_page
from app.function_partial_reuse import reusable_partial_cases, reusable_partial_views
from app.function_planning_state import function_planner_identity
from app.pipeline_failure_types import round_failures
from app.source_function_inventory import inventory_digest
from app.source_function_plan import function_instructions
from app.source_function_review import completed_original_links


def function_execution_context(build, publication):
    review, planning = build.review or {}, (build.review or {}).get("function_planning")
    if type(review.get("source_function_policy")) is not int or review["source_function_policy"] != 1:
        raise ValueError("Automatische Originalfunktionsprüfung besitzt keine gültige Prüfversion")
    if not isinstance(planning, dict):
        raise ValueError("Unabhängige Originalfunktionsplanung ist noch nicht vollständig")
    if type(planning.get("policy")) is not int or planning["policy"] != 1:
        raise ValueError("Unabhängige Originalfunktionsplanung besitzt keine gültige Prüfversion")
    inventory = function_inventory(review)
    planner = function_planner_identity(review, function_instructions)
    if planning.get("source_sha256") != inventory["source_sha256"] or planning.get("planner_sha256") != planner:
        raise ValueError("Originalfunktionen benötigen eine aktuelle unabhängige Prüfplanung")
    if not isinstance(planning.get("website_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", planning["website_sha256"]):
        raise ValueError("Eindeutige Prüfsumme der Website-Dateien fehlt")
    if review.get("source_tree") != publication.get("source_tree"):
        raise ValueError("Automatische Originalfunktionsprüfung gehört nicht zur veröffentlichten Website")
    plans = planning.get("pages")
    if not isinstance(plans, dict) or not set(plans) <= {str(page["source_page"]) for page in inventory["pages"]}:
        raise ValueError("Unabhängige Originalfunktionsplanung enthält fehlende oder fremde Seiten")
    issues = {}
    if inventory.get("ownership_findings"):
        issues["ownership"] = {"path": "Website", "code": "check-not-executable", "issues": inventory["ownership_findings"]}
    if not inventory["capture_complete"]:
        issues["capture"] = {"path": "Website", "code": "source-incomplete"}
    for page in inventory["pages"]:
        key = str(page["source_page"])
        try:
            plan = validate_function_plan(plans[key], {"pages": [page]})
            unresolved = [entry["id"] for entry in plan["capabilities"] if entry["status"] == "UNSUPPORTED"]
            if unresolved:
                issues["unsupported:" + key] = {"path": page["path"], "code": "unsupported-function", "capabilities": unresolved}
        except (ValueError, KeyError, TypeError) as error:
            issues[key] = {"path": page["path"], "code": "check-not-executable", "message": str(error)[:4000]}
    identity = {
        "build_id": build.id,
        **{name: publication[name] for name in ["commit", "sequence", "source_tree"]},
        **{name: planning[name] for name in ["source_sha256", "website_sha256", "planner_sha256"]},
    }
    saved = review.get("function_execution", {})
    execution = dict(saved) if saved.get("identity") == identity else {"identity": identity, "pages": {}, "current": None, "attempts": {}}
    execution["pages"] = dict(execution["pages"])
    execution["page_inputs"], execution["page_dependencies"], execution["case_dependencies"] = {}, {}, {}
    execution["fingerprint_policy"] = 4
    for page in inventory["pages"]:
        key = str(page["source_page"])
        if key not in plans:
            continue
        try:
            execution["page_inputs"][key] = page_execution_fingerprint(review, page, plans[key])
            execution["page_dependencies"][key] = page_execution_fingerprint(review, page, plans[key], include_plan=False)
            execution["case_dependencies"][key] = {case["id"]: case_execution_fingerprint(review, page, case) for case in plans[key]["cases"]}
        except (ValueError, KeyError, TypeError, OSError) as error:
            execution.setdefault("reuse_unavailable", []).append({"source_page": key, "message": str(error)[:2000]})
    execution["case_plans"] = {key: plan["cases"] for key, plan in plans.items()}
    execution["plan_hashes"] = {key: inventory_digest(plan) for key, plan in plans.items()}
    if saved.get("identity") != identity:
        for page in inventory["pages"]:
            key = str(page["source_page"])
            if key in plans:
                try:
                    result = reusable_page(build, execution, page, plans[key])
                    if result:
                        execution["pages"][key] = result
                    else:
                        cases = reusable_partial_cases(build, inventory, page, plans[key], execution)
                        if cases:
                            execution.setdefault("reused_cases", {})[key] = cases
                        views = reusable_partial_views(build, execution, inventory, page, plans[key])
                        if views:
                            execution.setdefault("reused_views", {})[key] = views
                except round_failures:
                    execution.setdefault("reuse_unavailable", []).append(key)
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
