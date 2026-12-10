from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import wait as wait_for_goals
from threading import Lock

from app.goal_capacity import goal_thread, limited_goal, maximum_parallel_goals, maximum_parallel_mapping_goals

goal_workers = ThreadPoolExecutor(max_workers=maximum_parallel_goals, thread_name_prefix="website-goal")
mapping_workers = ThreadPoolExecutor(max_workers=maximum_parallel_mapping_goals, thread_name_prefix="website-mapping")


class GoalExecutor:
    workers, mapping = goal_workers, False

    def __init__(self):
        self.futures, self.lock, self.closed = set(), Lock(), False

    def __enter__(self):
        return self

    def __exit__(self, *arguments):
        self.shutdown(wait=True)

    def submit(self, function, *arguments, **keywords):
        with self.lock:
            if self.closed:
                raise RuntimeError("Goal-Ausführung ist bereits beendet")
            if not getattr(goal_thread, "active", False):
                future = self.workers.submit(limited_goal(function, mapping=self.mapping), *arguments, **keywords)
                self.futures.add(future)
                return future
            future = Future()
            self.futures.add(future)
        if future.set_running_or_notify_cancel():
            try:
                future.set_result(function(*arguments, **keywords))
            except BaseException as error:
                future.set_exception(error)
        return future

    def shutdown(self, wait=True, *, cancel_futures=False):
        with self.lock:
            self.closed = True
            futures = tuple(self.futures)
        if cancel_futures:
            for future in futures:
                future.cancel()
        if wait and futures:
            wait_for_goals([future for future in futures if not future.cancelled()])


class MappingExecutor(GoalExecutor):
    workers, mapping = mapping_workers, True
