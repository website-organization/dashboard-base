import hashlib
import secrets
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.agent_assessment import assess_source_functions
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories, publish_browser_request
from app.models import Customer, WebsiteBuild
from app.preview_address import preview_url
from app.source_function_cleanup import remove_function_request
from app.source_function_files import function_payload_bytes, publish_function_payload
from app.source_function_receipt import read_function_receipt
from app.website_browser_assessment import assess_browser_page
from app.website_browser_program import browser_page_payload, iteration_browser_targets, prepare_browser_program
from app.website_browser_receipt import inspect_browser_receipt
from app.website_inspection_access import inspection_authorization
from app.website_instruction_inspection import instruction_findings, instruction_inspection_schema, instruction_targets
from app.website_planning_validation import validate_schema


def inspect_project_browser(progress, context, workspace, inherited):
    number = context["round"]
    state = deepcopy(progress.state.get("iteration_browser") or {})
    if state.get("round") != number:
        state = {"round": number, "pages": {}, "current": None}
        progress.save("ITERATION_BROWSER", iteration_browser=state)
    requests, responses = browser_directories()
    for target in iteration_browser_targets(context):
        identifier, path = target["page"]["id"], target["page"]["path"]
        page = state["pages"].get(identifier)
        if page and page.get("complete"):
            continue
        if page is None:
            page = {"program": prepare_browser_program(context, target, workspace)}
            state["pages"][identifier] = page
            progress.save("ITERATION_BROWSER", iteration_browser=deepcopy(state))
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
            inspect_browser_receipt(page["proof"], current, page["program"], path, progress.build_id, number)
            progress.save("ITERATION_BROWSER_RECEIVED", iteration_browser=deepcopy(state))
        if "proof" in page:
            checked = inspect_browser_receipt(page["proof"], current, page["program"], path, progress.build_id, number)
            assess_browser_page(progress, workspace, state, target, context, checked)
            remove_function_request(requests, current["id"])
            continue
        if datetime.fromisoformat(current["expires_at"]) <= datetime.now(UTC):
            page.update(
                complete=True,
                status="FAILED",
                findings=[
                    {
                        "id": uuid4().hex,
                        "status": "OPEN",
                        "problem": "Browserprüfung lieferte innerhalb ihrer Laufzeit keinen Nachweis",
                        "evidence": "Abgelaufener Browserauftrag: " + current["id"],
                        "expected": "Vollständiger Playwright-Nachweis der Vorschauseite",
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
    return complete_project_browser(context, state, inherited)


def complete_project_browser(context, state, inherited):
    targets = instruction_targets(context, "implementation")
    schema = instruction_inspection_schema(targets)
    candidate = assess_source_functions(
        {
            "instructions": (
                "Prüfe die tatsächlichen Playwright-Ergebnisse und ihre bereits unabhängig bewerteten Bildbelege gegen die aktuellen Seitenpläne. "
                "Prüfe ab Schleife 2 ausschließlich die aktuellen Anweisungen und Phasenergebnisse. "
                "Bewerte jede Position aus required_instruction_checks einzeln unter instruction_checks mit aktuellem Nachweis. "
                "Übernimm alle offenen Umsetzungsprobleme. Bewerte jeden übergebenen Befund mit seiner id unter resolutions. "
                "Ein Problem ist nur mit einem konkreten aktuellen Browserbeleg behoben. Fehlende oder fehlgeschlagene Prüfungen sind kein Erfolg."
            ),
            "context": context,
            "browser": state["pages"],
            "inherited": inherited,
            "required_instruction_checks": targets,
        },
        schema,
        document_input=True,
    )
    validate_schema(candidate, schema)
    resolutions = {entry["id"]: entry for entry in candidate["resolutions"]}
    if set(resolutions) != {entry["id"] for entry in inherited}:
        raise ValueError("Vorschauprüfung muss jeden übernommenen Umsetzungsbefund bewerten")
    findings = [
        {
            **entry,
            "status": "RESOLVED" if resolutions[entry["id"]]["resolved"] else "OPEN",
            "resolution_evidence": resolutions[entry["id"]]["evidence"],
        }
        for entry in inherited
    ]
    findings.extend(deepcopy(finding) for page in state["pages"].values() for finding in page["findings"])
    findings.extend({"id": uuid4().hex, "status": "OPEN", **entry} for entry in candidate["findings"])
    findings.extend(instruction_findings(candidate, targets))
    if candidate["status"] == "FAILED" and not any(entry["status"] == "OPEN" for entry in findings):
        findings.append({"id": uuid4().hex, "status": "OPEN", "problem": candidate["evidence"], "evidence": candidate["evidence"]})
    passed = candidate["status"] == "PASSED" and all(page["status"] == "PASSED" for page in state["pages"].values())
    passed = passed and not any(entry["status"] == "OPEN" for entry in findings)
    return {
        "status": "PASSED" if passed else "FAILED",
        "findings": findings,
        "evidence": candidate["evidence"],
        "pages": state["pages"],
        "instruction_checks": candidate.get("instruction_checks", {}),
    }
