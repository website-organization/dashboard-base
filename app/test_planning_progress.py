from contextlib import contextmanager
from datetime import UTC, datetime

from app.build_progress import JobLeaseLost, check_job_lease
from app.database import database
from app.planning_progress_files import planning_progress_file
from app.planning_tracker import PlanningTracker, current_planning_tracker


def initialize_test_planning(progress, pages):
    check_job_lease(lock=True)
    with planning_progress_file(progress.build_id, progress.state["pipeline"]["round"], 4) as value:
        value["total_pages"] = len(pages)
        for page in pages:
            key = str(page["source_page"])
            original = progress.state.get("source", {}).get("pages", [])[page["source_page"]]
            value["scopes"][key] = {
                "status": "PENDING",
                "model_calls": [],
                **value["scopes"].get(key, {}),
                "key": key,
                "label": original.get("title") or page["path"],
                "path": page["path"],
                "source_url": original.get("url"),
                "positions": len(page["capabilities"]),
            }
        value["updated_at"] = datetime.now(UTC).isoformat()
    database.session.commit()


@contextmanager
def track_test_page(progress, page, plans, blocked):
    key = str(page["source_page"])
    tracker = PlanningTracker(progress, key, 4).start()
    error = None
    try:
        with tracker.bound():
            yield
    except BaseException as failure:
        error = failure
        raise
    finally:
        if not isinstance(error, JobLeaseLost):

            def finish(scope):
                reused = key in plans and len(scope.get("model_calls", [])) == tracker.initial_calls
                scope.update(
                    status="FAILED" if error or key in blocked else "PLANNED" if key in plans else "BLOCKED",
                    finished_at=datetime.now(UTC).isoformat(),
                    reused=reused,
                    step="Gespeicherten Prüfplan übernommen" if reused else "Prüfplan gespeichert" if key in plans else "Prüfplanung mit Befunden",
                    error=str(error)[:2000] if error else None,
                )

            tracker.update(finish, "FINISHED")


def test_planning_step(text):
    tracker = current_planning_tracker.get()
    if tracker is not None:
        tracker.update(lambda scope: scope.update(step=text), "STEP")
