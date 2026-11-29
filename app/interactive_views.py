from sqlalchemy import select

from app.database import database
from app.e2e_release_records import mock_recorded_versions
from app.interactive_definition import interactive_control, interactive_slug, interactive_steps, interactive_username
from app.mock_catalog import mock_live_hostname, mock_original_url
from app.models import Customer, MockBrowserTask, MockRunSite
from app.portal_address import admin_review_url

terminal_titles = {
    "PASSED": "Fachlicher Durchlauf abgeschlossen",
    "REJECTED": "Lead abgelehnt – Fachlicher Durchlauf beendet",
    "CANCELLED": "Testlauf abgebrochen",
    "FAILED": "Testlauf fehlgeschlagen",
}


def interactive_run_record(run):
    control = interactive_control(run.report)
    case = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id)).one()
    customer = database.session.get(Customer, case.customer_id) if case.customer_id else None
    tasks = list(database.session.scalars(select(MockBrowserTask).where(MockBrowserTask.case_id == case.id).order_by(MockBrowserTask.created_at)))
    screenshots = [
        {"label": task.operation + " · " + item["name"], "url": f"/api/mock-websites/browser-tasks/{task.id}/images/{index}"}
        for task in tasks
        for index, item in enumerate((task.proof or {}).get("images", []))
    ]
    title, role = interactive_steps.get(case.stage, ("Eigene Daten werden bereinigt", "SYSTEM"))
    if control["mode"] == "INTERACTIVE" and case.stage == "UPDATE":
        title = "Weitere Promptänderung starten oder Lauf bereinigen"
    if run.active_slot is None:
        title, role = "Testdaten und Veröffentlichungen bereinigt", "SYSTEM"
    elif run.status == "RESETTING":
        title, role = "Eigene Daten und Veröffentlichungen werden bereinigt", "SYSTEM"
    elif control["status"] in terminal_titles:
        title, role = terminal_titles[control["status"]], "SYSTEM"
    error = next((event["error"] for event in reversed(control.get("events", [])) if event["event"] == "FAILED"), run.error)
    return {
        "id": run.id,
        "mode": control["mode"],
        "status": control["status"],
        "stage": case.stage,
        "title": title,
        "role": role,
        "revision": control["revision"],
        "admin_changes": control["admin_changes"],
        "updates": control["updates"],
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
        "cleanup_status": control.get("cleanup_status"),
        "cleanup_error": control.get("cleanup_error"),
        "error": error,
        "cleaned": run.active_slot is None,
        "customer_url": admin_review_url(customer.access_code) if customer else None,
        "customer_code": customer.access_code if customer else None,
        "freelancer_username": interactive_username,
        "original_url": mock_original_url(interactive_slug),
        "live_url": "https://" + mock_live_hostname(interactive_slug) + "/",
        "report_url": f"/api/interactive-tests/runs/{run.id}/report",
        "screenshots": screenshots,
        "events": control.get("events", []),
        "branches": [{key: value for key, value in branch.items() if key != "report"} for branch in control.get("branches", [])],
        "mocked": ["EXTERNAL_MAIL_DELIVERY", "PAYMENT"],
        "software_versions": mock_recorded_versions(run),
    }
