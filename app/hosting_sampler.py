import logging
import threading

logger = logging.getLogger(__name__)


def sample_hosting(application):
    from app.hosting_refresh import refresh_hosting_measurements

    with application.app_context():
        refresh_hosting_measurements()


def start_hosting_sampler(application, stopped=None):
    if not application.config.get("WEBSITE_HOSTING_DIRECTORY"):
        return None
    stopped = stopped if stopped is not None else threading.Event()

    def run():
        while not stopped.is_set():
            try:
                sample_hosting(application)
            except Exception as error:
                logger.error("Hosting-Messwertübernahme fehlgeschlagen: %s", type(error).__name__)
            stopped.wait(30)

    thread = threading.Thread(target=run, name="hosting-measurement-sampler", daemon=True)
    thread.start()
    return thread
