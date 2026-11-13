import json
from datetime import UTC, datetime, timedelta

from flask import current_app
from sqlalchemy import select

from app.database import database
from app.mock_browser_files import browser_directories
from app.mock_step_plan import case_step_plan, website_scenario
from app.mock_step_records import recorded_cleanup, recorded_steps
from app.mock_step_views import mock_run_logs, recorded_build_diagnostics
from app.models import MockBrowserTask, MockRun, MockRunSite


def browser_ready():
    try:
        _, responses = browser_directories()
        path = responses / ".ready"
        expected_uid = current_app.config["MOCK_BROWSER_UID"]
        if path.is_symlink() or not path.is_file() or path.stat().st_uid != expected_uid or path.stat().st_size > 1024:
            return False
        value = json.loads(path.read_text())
        checked = datetime.fromisoformat(value["at"])
        return bool(
            value["protocol"] == 1
            and value["uid"] == expected_uid
            and datetime.now(UTC) - timedelta(seconds=20) <= checked <= datetime.now(UTC) + timedelta(seconds=5)
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def case_record(case):
    images, checks = [], []
    tasks = database.session.scalars(select(MockBrowserTask).where(MockBrowserTask.case_id == case.id).order_by(MockBrowserTask.created_at))
    for task in tasks:
        proof = task.proof or {}
        checks.append(
            {
                "operation": task.operation,
                "status": task.status,
                "checked_at": proof.get("checkedAt"),
                "checks": proof.get("checks", []),
                "error": proof.get("error"),
            }
        )
        for index, image in enumerate((task.proof or {}).get("images", [])):
            images.append(
                {
                    "task_id": task.id,
                    "index": index,
                    "label": task.operation + " · " + image["name"],
                    "url": f"/api/mock-websites/browser-tasks/{task.id}/images/{index}",
                }
            )
    return {
        "slug": case.slug,
        "stage": case.stage,
        "complete": case.report.get("complete") is True,
        "invoice_generated": bool(case.invoice_message),
        "invoice_delivery": case.report.get("invoice_delivery", {}).get("status"),
        "payment": case.report.get("payment", {}).get("status"),
        "initial_live": bool(case.report.get("initial_live_task_id")),
        "updated_live": bool(case.report.get("updated_live_task_id")),
        "reset_complete": case.stage == "RESET_COMPLETE",
        "preview_retired": case.report.get("preview_retirement", {}).get("status") == "PASSED",
        "retirement_source_preserved": case.report.get("preview_retirement", {}).get("source_preserved"),
        "screenshots": images,
        "browser_checks": checks,
        "step_evidence": recorded_steps(case.report, case_step_plan(case.slug, website_scenario(case.report))),
        "build_diagnostics": recorded_build_diagnostics(case),
    }


def run_record(run):
    cases = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == run.id).order_by(MockRunSite.slug))
    return {
        "id": run.id,
        "status": run.status,
        "stage": run.stage,
        "error": run.error,
        "reset_error": run.report.get("reset_error"),
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "cases": [case_record(case) for case in cases],
        "cleanup_step": recorded_cleanup(run.report),
        **mock_run_logs(run.id),
    }


def run_status():
    runs = database.session.scalars(
        select(MockRun).where(~MockRun.report.has_key("interactive")).order_by(MockRun.created_at.desc(), MockRun.id.desc()).limit(10)
    )
    return {"runtime_ready": browser_ready(), "runs": [run_record(run) for run in runs]}
