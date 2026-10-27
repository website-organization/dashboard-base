bind = "0.0.0.0:5000"
workers = 1
threads = 8


def post_worker_init(worker):
    import os

    from app.worker import start_worker

    if os.environ.get("WORKER_ENABLED") == "true":
        start_worker(worker.wsgi)
