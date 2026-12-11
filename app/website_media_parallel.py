from copy import deepcopy
from queue import Empty, Queue
from threading import Event

from flask import current_app, g

from app.database import database
from app.goal_executor import GoalExecutor
from app.job_process import check_process_job
from app.pipeline_failure_types import external_failure
from app.pipeline_round_actions import record_round_action


def parallel_media(progress, tasks, records, run):
    application = current_app._get_current_object()
    envelope = deepcopy(g.get("job_envelope"))
    updates, stopped = Queue(), Event()

    def worker(task):
        with application.app_context():
            if envelope:
                g.job_envelope = deepcopy(envelope)

            def verify():
                if stopped.is_set():
                    raise RuntimeError("Medienaufbereitung wurde unterbrochen")

            g.technical_cleanup_observer = verify
            try:
                return run(task, lambda **values: updates.put((task["id"], deepcopy(values))))
            finally:
                database.session.remove()

    executor = GoalExecutor()
    futures = {executor.submit(worker, task): task for task in tasks if records.get(task["id"], {}).get("status") not in {"COMPLETED", "SKIPPED"}}
    failures = []
    try:
        while futures or not updates.empty():
            check_process_job()
            changed = False
            try:
                message = updates.get(timeout=0.1)
                while True:
                    identifier, values = message
                    records[identifier] = {**records.get(identifier, {}), **values}
                    if values.get("status") in {"RUNNING", "COMPLETED", "FAILED", "SKIPPED"}:
                        record_round_action(progress, 9, "medium:" + identifier, "COMPLETED" if values["status"] == "SKIPPED" else values["status"])
                    changed = True
                    message = updates.get_nowait()
            except Empty:
                pass
            for future, task in list(futures.items()):
                if not future.done():
                    continue
                del futures[future]
                try:
                    future.result()
                except Exception as error:
                    if external_failure(error):
                        raise
                    failures.append(str(error))
                    records.setdefault(task["id"], {}).update(status="FAILED", error=str(error))
                    record_round_action(progress, 9, "medium:" + task["id"], "FAILED")
                changed = True
            if changed:
                progress.verify()
                progress.save("MEDIA_PREPARATION", media_preparation={"model": "gpt-6.1-terra", "parallelism": 64, "media": deepcopy(records)})
    finally:
        stopped.set()
        for future in futures:
            future.cancel()
        executor.shutdown(wait=True, cancel_futures=True)
    if failures:
        raise ValueError("Medienaufbereitung fehlgeschlagen: " + " | ".join(failures))
