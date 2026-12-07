bind = "0.0.0.0:5000"
workers = 1
threads = 16


def post_worker_init(worker):
    import os

    from app.runtime_tracking import start_runtime_tracking
    from app.worker import start_worker

    if os.environ.get("WORKER_ENABLED") == "true":
        start_runtime_tracking(worker.wsgi)
        start_worker(worker.wsgi)


def worker_exit(server, worker):
    stop = getattr(worker.wsgi, "extensions", {}).get("stop_runtime_tracking")
    if stop:
        stop()
