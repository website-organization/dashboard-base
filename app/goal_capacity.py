from contextlib import contextmanager
from functools import wraps
from threading import BoundedSemaphore, local

from app.job_process import check_process_job

maximum_parallel_goals = 64
maximum_parallel_mapping_goals = 128
goal_slots = BoundedSemaphore(maximum_parallel_goals)
mapping_slots = BoundedSemaphore(maximum_parallel_mapping_goals)
goal_thread = local()


@contextmanager
def goal_capacity(mapping=False):
    if getattr(goal_thread, "active", False):
        check_process_job()
        yield
        return
    check_process_job()
    slots = mapping_slots if mapping else goal_slots
    while not slots.acquire(timeout=0.25):
        check_process_job(cached=True)
    try:
        goal_thread.active = True
        check_process_job()
        yield
    finally:
        goal_thread.active = False
        slots.release()


def limited_goal(function, *, mapping=False):
    @wraps(function)
    def run(*arguments, **keywords):
        with goal_capacity(mapping):
            return function(*arguments, **keywords)

    return run
