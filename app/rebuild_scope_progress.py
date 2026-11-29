from contextlib import contextmanager

from app.planning_tracker import PlanningTracker, current_planning_tracker


def scope_tracker(progress, page_index):
    return PlanningTracker(progress, "global" if page_index is None else str(page_index)).start()


@contextmanager
def tracked_scope(progress, page_index, state, prepared=None):
    tracker = prepared[2] if prepared is not None and len(prepared) > 2 else scope_tracker(progress, page_index)
    with tracker.bound():
        yield
        tracker.finish(state)


@contextmanager
def model_progress(attempt):
    tracker = current_planning_tracker.get()
    if tracker is None:
        yield
    else:
        with tracker.model_call(attempt > 0):
            yield


def model_feedback(error):
    tracker = current_planning_tracker.get()
    if tracker is not None:
        tracker.feedback(error)
