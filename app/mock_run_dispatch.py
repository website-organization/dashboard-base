import hashlib
import re
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text

from app.build_progress import check_job_lease
from app.database import database
from app.e2e_release_records import record_mock_execution
from app.interactive_definition import interactive_control
from app.job_deferred import JobDeferred
from app.mock_browser_failures import BrowserStepFailure
from app.mock_preview_retirement import retire_case_preview
from app.mock_run_business import configure_case_domain, inspect_case_invoice, inspect_case_live, order_case, pay_case
from app.mock_run_prepare import prepare_case
from app.mock_run_preview import accept_case_version, inspect_case_preview, request_case_update, wait_initial_mail
from app.mock_run_reset import begin_reset, reset_mock_run
from app.mock_step_runtime import record_case_event, record_cleanup_pause, start_case_step
from app.models import MockRun, MockRunSite

steps = {
    "PREPARE": prepare_case,
    "RETIRE_PREVIEW": retire_case_preview,
    "INITIAL_BUILD": inspect_case_preview,
    "INITIAL_MAIL": wait_initial_mail,
    "INITIAL_ACCEPT": accept_case_version,
    "ORDER": order_case,
    "INVOICE": inspect_case_invoice,
    "PAYMENT": pay_case,
    "DOMAIN": configure_case_domain,
    "LIVE": inspect_case_live,
    "UPDATE": request_case_update,
    "UPDATED_BUILD": lambda case: inspect_case_preview(case, updated=True),
    "UPDATED_ACCEPT": lambda case: accept_case_version(case, updated=True),
    "UPDATED_LIVE": lambda case: inspect_case_live(case, updated=True),
}


@contextmanager
def run_lock(identifier):
    key = int.from_bytes(hashlib.sha256(identifier.encode()).digest()[:4], "big") & 0x7FFFFFFF
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(84751021, :identifier)"), {"identifier": key})
        connection.commit()
        if not acquired:
            raise JobDeferred("MOCK_SCENARIO_PENDING", 5)
        try:
            yield
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(84751021, :identifier)"), {"identifier": key})
            connection.commit()


def advance_mock_run(payload):
    if not isinstance(payload, dict) or set(payload) != {"run_id"} or not isinstance(payload["run_id"], str):
        raise ValueError("Eindeutiger Mock-Testlauf erforderlich")
    identifier = payload["run_id"]
    if not re.fullmatch(r"[a-f0-9]{32}", identifier):
        raise ValueError("Gültige Mock-Testkennung erforderlich")
    with run_lock(identifier):
        check_job_lease()
        run = database.session.get(MockRun, identifier)
        if not run or run.active_slot is None:
            return
        if interactive_control(run.report):
            from app.interactive_runtime import advance_interactive_run

            advance_interactive_run(identifier)
            return
        record_mock_execution(run)
        if run.status == "RESETTING":
            try:
                reset_mock_run(identifier)
            except JobDeferred as error:
                database.session.rollback()
                record_cleanup_pause(identifier, error.reason)
                raise
            except Exception as error:
                database.session.rollback()
                record_cleanup_pause(identifier, "MOCK_SCENARIO_PENDING", type(error).__name__)
                raise JobDeferred("MOCK_SCENARIO_PENDING", 30) from None
        else:
            case_id, stage = None, None
            try:
                if datetime.now(UTC) - run.created_at > timedelta(hours=2):
                    raise TimeoutError("Gesamttest überschreitet das Zeitlimit")
                cases = database.session.scalars(select(MockRunSite).where(MockRunSite.run_id == identifier).order_by(MockRunSite.id)).all()
                if len(cases) != 2:
                    raise ValueError("Gesamttest benötigt genau zwei eigene Mock-Websites")
                case = next((case for case in cases if case.stage != "COMPLETE"), None)
                if case:
                    action = steps.get(case.stage)
                    if action is None:
                        raise ValueError("Unbekannter Mock-Testschritt")
                    case_id, stage = case.id, case.stage
                    start_case_step(case.id)
                    action(case)
                else:
                    begin_reset(identifier)
            except JobDeferred as error:
                database.session.rollback()
                record_case_event(case_id, stage, wait_reason=error.reason)
                raise
            except Exception as error:
                database.session.rollback()
                failure = error.code if isinstance(error, BrowserStepFailure) else type(error).__name__
                record_case_event(case_id, stage, error=failure)
                begin_reset(identifier, failure)
        database.session.expire_all()
        if database.session.get(MockRun, identifier).active_slot is not None:
            database.session.rollback()
            raise JobDeferred("MOCK_SCENARIO_PENDING", 2)
