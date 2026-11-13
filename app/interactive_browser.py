from sqlalchemy import select

from app.database import database
from app.interactive_recovery_archive import archived_browser_recovery, browser_recovery_receipt
from app.interactive_recovery_proof import recovered_browser_failure
from app.mock_browser import run_browser_step
from app.mock_run_checks import publication_version
from app.models import MockBrowserTask


def finish_requested_browser(case, operation, selected):
    version = publication_version(selected["build_id"], selected["publication"])
    identifier = database.session.scalar(
        select(MockBrowserTask.id).where(
            MockBrowserTask.case_id == case.id, MockBrowserTask.operation == operation, MockBrowserTask.version == version
        )
    )
    if identifier is not None:
        run_browser_step(case.id, operation, version)


def require_completed_browser_tasks(case):
    incomplete = database.session.scalars(select(MockBrowserTask).where(MockBrowserTask.case_id == case.id, MockBrowserTask.status != "PASSED"))
    receipts = []
    for task in incomplete:
        if archived_browser_recovery(case, task):
            continue
        if not recovered_browser_failure(case, task):
            raise ValueError("Angeforderte Browsernachweise sind noch nicht vollständig bestanden")
        receipts.append(browser_recovery_receipt(task))
    return receipts
