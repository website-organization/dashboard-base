from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event, Lock
from unittest import TestCase
from unittest.mock import patch

from app.goal_capacity import limited_goal
from app.goal_executor import GoalExecutor, MappingExecutor


class GoalCapacityCases(TestCase):
    def test_multiple_jobs_share_64_general_and_128_separate_mapping_workers(self):
        release, general_full, mapping_full = Event(), Event(), Event()
        lock, active, peaks = Lock(), {False: 0, True: 0}, {False: 0, True: 0}

        @limited_goal
        def model(mapping):
            with lock:
                active[mapping] += 1
                peaks[mapping] = max(peaks[mapping], active[mapping])
                if active[False] == 64:
                    general_full.set()
                if active[True] == 128:
                    mapping_full.set()
            try:
                if not release.wait(10):
                    raise RuntimeError("Arbeitsfreigabe fehlt")
                return mapping
            finally:
                with lock:
                    active[mapping] -= 1

        executors = [GoalExecutor(), GoalExecutor(), MappingExecutor(), MappingExecutor()]
        futures = []
        try:
            for index in range(80):
                futures.append(executors[index % 2].submit(model, False))
            for index in range(144):
                futures.append(executors[2 + index % 2].submit(model, True))
            self.assertTrue(general_full.wait(5))
            self.assertTrue(mapping_full.wait(5))
            self.assertEqual(active, {False: 64, True: 128})
            self.assertTrue(all(not future.done() for future in futures))
            release.set()
            for future in futures:
                future.result(timeout=5)
            self.assertEqual(peaks, {False: 64, True: 128})
        finally:
            release.set()
            for executor in executors:
                executor.shutdown(wait=True, cancel_futures=True)

    def test_serial_calls_share_capacity_and_release_it_after_failure_or_pause(self):
        slots, entered, release = BoundedSemaphore(1), Event(), Event()

        @limited_goal
        def model():
            entered.set()
            release.wait(5)
            raise ValueError("Own failed model")

        with patch("app.goal_capacity.goal_slots", slots), ThreadPoolExecutor(max_workers=1) as serial:
            slots.acquire()
            with (
                patch("app.goal_capacity.check_process_job", side_effect=[None, RuntimeError("Own paused job")]),
                self.assertRaisesRegex(RuntimeError, "paused"),
            ):
                limited_goal(lambda: None)()
            slots.release()
            future = serial.submit(model)
            try:
                self.assertTrue(entered.wait(5))
                self.assertFalse(slots.acquire(blocking=False))
            finally:
                release.set()
            with self.assertRaisesRegex(ValueError, "failed model"):
                future.result(timeout=5)
            self.assertTrue(slots.acquire(blocking=False))
            slots.release()

    def test_nested_goals_use_current_slot_and_cancelled_job_does_not_close_shared_pool(self):
        @limited_goal
        def nested():
            with GoalExecutor() as children:
                return children.submit(lambda: 42).result(timeout=2)

        first, second = GoalExecutor(), GoalExecutor()
        try:
            self.assertEqual(first.submit(nested).result(timeout=5), 42)
            first.shutdown(wait=True, cancel_futures=True)
            with self.assertRaises(RuntimeError):
                first.submit(lambda: None)
            self.assertEqual(second.submit(lambda: 43).result(timeout=5), 43)
        finally:
            first.shutdown(wait=True, cancel_futures=True)
            second.shutdown(wait=True, cancel_futures=True)

    def test_cancelling_queued_job_does_not_wait_for_other_jobs(self):
        release, full, stopped, lock = Event(), Event(), Event(), Lock()
        started = 0

        def working():
            nonlocal started
            with lock:
                started += 1
                if started == 64:
                    full.set()
            release.wait(5)

        occupied, queued = GoalExecutor(), GoalExecutor()
        with ThreadPoolExecutor(max_workers=1) as controller:
            try:
                for _ in range(64):
                    occupied.submit(working)
                self.assertTrue(full.wait(5))
                future = queued.submit(lambda: 42)

                def stop():
                    queued.shutdown(wait=True, cancel_futures=True)
                    stopped.set()

                controller.submit(stop)
                self.assertTrue(stopped.wait(1))
                self.assertTrue(future.cancelled())
                self.assertFalse(release.is_set())
            finally:
                release.set()
                queued.shutdown(wait=True, cancel_futures=True)
                occupied.shutdown(wait=True, cancel_futures=True)
