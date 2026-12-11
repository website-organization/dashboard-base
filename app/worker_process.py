from app import create_app
from app.worker import start_worker


def run_worker_process():
    application = create_app()
    thread = start_worker(application)
    while thread.is_alive():
        thread.join(timeout=1)
    raise RuntimeError("Die Hintergrundverarbeitung wurde unerwartet beendet")


if __name__ == "__main__":
    run_worker_process()
