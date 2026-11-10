from datetime import UTC, datetime

from app.admin_lead_fixture import cleanup_lead_fixture
from app.admin_test_runner import save_test_report
from app.build_progress import JobLeaseLost
from app.database import database
from app.job_deferred import JobDeferred
from app.mock_browser_files import browser_directories


def cleanup_or_wait(state):
    try:
        cleanup_lead_fixture(state)
    except JobLeaseLost:
        raise
    except Exception:
        database.session.rollback()
        save_test_report({"status": "RUNNING", "checks": [], "error": "OWN_TEST_CLEANUP_PENDING"})
        raise JobDeferred("ADMIN_LEAD_CLEANUP_PENDING", 15) from None


def lead_browser_directories(state):
    try:
        return browser_directories()
    except (ValueError, OSError):
        if not state:
            raise
        if datetime.now(UTC) < datetime.fromisoformat(state["expires_at"]):
            raise JobDeferred("ADMIN_LEAD_BROWSER_UNAVAILABLE", 15) from None
        cleanup_or_wait(state)
        save_test_report(
            {
                "status": "FAILED",
                "checks": [],
                "completed_at": datetime.now(UTC).isoformat(),
                "error": "LEAD_BROWSER_UNAVAILABLE",
            }
        )
        return None
