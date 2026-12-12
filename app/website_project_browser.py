import hashlib
import secrets
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.models import Customer, WebsiteBuild
from app.preview_address import preview_url
from app.source_function_cleanup import remove_function_request
from app.source_function_files import function_payload_bytes, publish_function_payload
from app.source_function_receipt import read_function_receipt
from app.website_browser_assessment import assess_browser_page
from app.website_browser_plan import browser_phase_errors, prepare_browser_programs
from app.website_browser_program import browser_page_payload, iteration_browser_targets
from app.website_browser_receipt import inspect_browser_receipt
from app.website_browser_summary import complete_project_browser
from app.website_inspection_access import inspection_authorization
from app.website_inspection_sampling import selected_browser_target


def inspect_project_browser(progress, context, workspace, inherited, change_programs=None):
    inherited = [entry for entry in inherited if entry not in browser_phase_errors(inherited)]
    number = context["round"]
    state = deepcopy(progress.state.get("iteration_browser") or {})
    if change_programs is None and (state.get("round") != number or state.get("planning_policy") != 3):
        from app.website_view_inspection import inspect_website_views

        return inspect_website_views(progress, context, workspace, inherited)
    if state.get("round") != number or state.get("planning_policy") != 3:
        state = {"round": number, "pages": {}, "current": None, "sampling_policy": 1, "planning_policy": 3}
        progress.save("ITERATION_BROWSER", iteration_browser=state)
    requests, responses = browser_directories()
    targets = change_programs if change_programs is not None else iteration_browser_targets(context)
    if not state["pages"]:
        state["pages"] = (
            {target["page"]["id"]: {"path": target["page"]["path"], "program": target["program"], "change_only": True} for target in targets}
            if change_programs is not None
            else prepare_browser_programs(context, targets, workspace, inherited, progress, state)
        )
        progress.save("ITERATION_BROWSER", iteration_browser=deepcopy(state))
    for target in targets:
        identifier, path = target["page"]["id"], target["page"]["path"]
        page = state["pages"].get(identifier)
        if page and page.get("complete"):
            continue
        if page is None:
            continue
        if change_programs is None:
            target = selected_browser_target(target, page["program"])
        payload = browser_page_payload(page, path)
        current = state["current"]
        if current and current["page_id"] != identifier:
            raise ValueError("Aktiver Browserauftrag gehört nicht zur aktuellen Vorschauseite")
        if current is None:
            current = {
                "id": secrets.token_hex(16),
                "page_id": identifier,
                "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat(),
                "payload_sha256": hashlib.sha256(function_payload_bytes(payload)).hexdigest(),
            }
            state["current"] = current
            progress.save("ITERATION_BROWSER", iteration_browser=deepcopy(state))
        response = responses / (current["id"] + ".json")
        if "proof" not in page and response.exists():
            page["proof"] = read_function_receipt(response)
            inspect_browser_receipt(
                page["proof"], current, page["program"], path, progress.build_id, number, change_only=bool(page.get("change_only"))
            )
            progress.save("ITERATION_BROWSER_RECEIVED", iteration_browser=deepcopy(state))
        if "proof" in page:
            checked = inspect_browser_receipt(
                page["proof"], current, page["program"], path, progress.build_id, number, change_only=bool(page.get("change_only"))
            )
            assess_browser_page(progress, workspace, state, target, context, checked)
            remove_function_request(requests, current["id"])
            continue
        if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
            page.update(
                complete=True,
                status="BLOCKED",
                findings=[],
                execution_errors=[
                    {
                        "status": "NOT_CHECKED",
                        "path": path,
                        "problem": "Browserprüfung lieferte innerhalb ihrer Laufzeit keinen Nachweis",
                        "evidence": "Abgelaufener Browserauftrag: " + current["id"],
                        "element_ids": [identifier + ":" + case["id"] for case in page["program"]["cases"]],
                    }
                ],
            )
            state["current"] = None
            progress.save("ITERATION_BROWSER_EXPIRED", iteration_browser=deepcopy(state))
            remove_function_request(requests, current["id"])
            continue
        if publish_function_payload(requests, current["id"], payload) != current["payload_sha256"]:
            raise ValueError("Aktiver Browserauftrag wurde während seiner Bearbeitung verändert")
        build = database.session.get(WebsiteBuild, progress.build_id)
        customer = database.session.get(Customer, build.customer_id)
        task = {
            "kind": "iteration-inspection",
            "id": current["id"],
            "build_id": progress.build_id,
            "round": number,
            "slug": customer.slug,
            "origin": preview_url(customer.slug),
            "expires_at": current["expires_at"],
            "payload_sha256": current["payload_sha256"],
            "authorization": inspection_authorization(progress, customer, current),
        }
        publish_browser_request(requests, current["id"], task)
        raise JobDeferred("ITERATION_BROWSER_PENDING", 3)
    return state if change_programs is not None else complete_project_browser(context, state, inherited, workspace)
