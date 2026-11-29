import logging
import threading
import time

from flask import g

from app.database import database
from app.job_deferred import JobDeferred
from app.queue import claim, defer_job, finish, heartbeat

logger = logging.getLogger(__name__)


class IntegrationUnavailable(RuntimeError):
    pass


def dispatch(envelope):
    from app.workflows import handlers

    handler = handlers.get(envelope["kind"])
    if handler is None:
        raise IntegrationUnavailable("Auftragsverarbeitung nicht konfiguriert")
    handler(envelope["payload"])


def process_once(application):
    with application.app_context():
        envelope = claim()
        if not envelope:
            return False
        stopped = threading.Event()

        def renew():
            while not stopped.wait(20):
                try:
                    with application.app_context():
                        if not heartbeat(envelope):
                            return
                except Exception as error:
                    logger.error("Lease-Erneuerung fehlgeschlagen: %s", type(error).__name__)

        renewal = threading.Thread(target=renew, daemon=True)
        renewal.start()
        try:
            g.job_envelope = envelope
            dispatch(envelope)
            finish(envelope)
        except JobDeferred as error:
            defer_job(envelope, error)
        except Exception as error:
            finish(envelope, error)
        finally:
            stopped.set()
            renewal.join(timeout=5)
            database.session.remove()
        return True


def start_worker(application):
    from app.hosting_sampler import start_hosting_sampler
    from app.job_cleanup import start_job_cleanup

    start_hosting_sampler(application)
    start_job_cleanup(application)

    def run():
        from app.bank_schedule import schedule_bank_sync
        from app.demo_cleanup_schedule import schedule_demo_cleanup
        from app.demo_schedule import schedule_demo_windows
        from app.hosting_schedule import schedule_hosting_sync
        from app.mail_schedule import schedule_mail_sync
        from app.mock_run_schedule import schedule_mock_recovery
        from app.website_health_schedule import schedule_website_health

        next_sync = 0
        next_bank_sync = 0
        next_demo_sync = 0
        next_hosting_sync = 0
        next_mock_sync = 0
        next_health_sync = 0
        while True:
            if application.config.get("WEBSITE_STORAGE_DIRECTORY") and time.monotonic() >= next_health_sync:
                next_health_sync = time.monotonic() + 30
                try:
                    with application.app_context():
                        schedule_website_health()
                except Exception as error:
                    next_health_sync = time.monotonic() + 60
                    logger.error("Website-Prüfplan nicht verfügbar: %s", type(error).__name__)
            if application.config.get("MOCK_BROWSER_REQUESTS") and time.monotonic() >= next_mock_sync:
                next_mock_sync = time.monotonic() + 2
                try:
                    with application.app_context():
                        schedule_mock_recovery()
                except Exception as error:
                    next_mock_sync = time.monotonic() + 30
                    logger.error("Mock-Test-Wiederherstellung nicht verfügbar: %s", type(error).__name__)
            if application.config.get("WEBSITE_HOSTING_DIRECTORY") and time.monotonic() >= next_hosting_sync:
                next_hosting_sync = time.monotonic() + 2
                try:
                    with application.app_context():
                        schedule_hosting_sync()
                except Exception as error:
                    next_hosting_sync = time.monotonic() + 60
                    logger.error("Hosting-Synchronisation nicht verfügbar: %s", type(error).__name__)
            if application.config.get("WEBSITE_STORAGE_DIRECTORY") and time.monotonic() >= next_demo_sync:
                next_demo_sync = time.monotonic() + 30
                try:
                    with application.app_context():
                        schedule_demo_windows()
                        schedule_demo_cleanup()
                except Exception as error:
                    next_demo_sync = time.monotonic() + 60
                    logger.error("Demo-Fristen nicht verfügbar: %s", type(error).__name__)
            if application.config.get("BANK_CONFIG_FILE") and time.monotonic() >= next_bank_sync:
                next_bank_sync = time.monotonic() + 2
                try:
                    with application.app_context():
                        schedule_bank_sync()
                except Exception as error:
                    next_bank_sync = time.monotonic() + 60
                    logger.error("Bank-Synchronisation nicht verfügbar: %s", type(error).__name__)
            if application.config.get("GMAIL_CREDENTIALS_FILE") and time.monotonic() >= next_sync:
                next_sync = time.monotonic() + 2
                try:
                    with application.app_context():
                        schedule_mail_sync()
                except Exception as error:
                    next_sync = time.monotonic() + 60
                    logger.error("Mail-Synchronisation nicht verfügbar: %s", type(error).__name__)
            try:
                if process_once(application):
                    continue
            except Exception as error:
                logger.error("Worker nicht verfügbar: %s", type(error).__name__)
            threading.Event().wait(2)

    threading.Thread(target=run, name="persistent-job-worker", daemon=True).start()
