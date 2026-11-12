import unittest
from copy import deepcopy
from datetime import timedelta

from app.mock_step_evidence import finish_step, queue_step, start_step
from app.mock_step_values import checked_step_entries
from app.test_cases.mock_step_fixtures import started


class MockStepQueueCases(unittest.TestCase):
    def test_entered_phase_waits_before_first_execution_and_total_duration_includes_actual_queue_time(self):
        pending = queue_step([], "INITIAL_BUILD", started)
        original = deepcopy(pending)
        self.assertEqual((pending[0]["status"], pending[0]["attempts"], pending[0]["wait_reason"]), ("WAITING", 0, "MOCK_PHASE_EXECUTION_PENDING"))
        active = start_step(pending, "INITIAL_BUILD", started + timedelta(seconds=5))
        self.assertEqual((active[0]["status"], active[0]["attempts"]), ("RUNNING", 1))
        self.assertEqual(active[0]["started_at"], started.isoformat())
        result = finish_step(active, "INITIAL_BUILD", "PASSED", started + timedelta(seconds=7))
        self.assertEqual((result[0]["duration_ms"], result[0]["attempts"]), (7000, 1))
        self.assertEqual(pending, original)

    def test_queue_replay_preserves_pending_active_and_terminal_evidence_and_rejects_overlapping_other_phase(self):
        pending = queue_step([], "INITIAL_BUILD", started)
        active = start_step(pending, "INITIAL_BUILD", started + timedelta(seconds=1))
        passed = finish_step(active, "INITIAL_BUILD", "PASSED", started + timedelta(seconds=2))
        for entries in [pending, active, passed]:
            with self.subTest(status=entries[0]["status"]):
                before = deepcopy(entries)
                self.assertEqual(queue_step(entries, "INITIAL_BUILD", started + timedelta(seconds=10)), before)
                self.assertEqual(entries, before)
        with self.assertRaises(ValueError):
            queue_step(active, "INITIAL_MAIL", started)
        for stage in [None, [], True, "FOREIGN", "COMPLETE"]:
            with self.subTest(invalid_stage=stage), self.assertRaises(ValueError):
                queue_step([], stage, started)

    def test_unexecuted_queued_phase_can_stop_with_reason_but_never_claim_success_or_cleanup_retry(self):
        pending = queue_step([], "INITIAL_BUILD", started)
        for status in ["CANCELLED", "FAILED"]:
            with self.subTest(stopped=status):
                stopped = finish_step(pending, "INITIAL_BUILD", status, started + timedelta(seconds=3), "ADMIN_CANCELLED")
                self.assertEqual((stopped[0]["status"], stopped[0]["attempts"], stopped[0]["duration_ms"]), (status, 0, 3000))
        for replacement in [
            {"status": "RUNNING"},
            {"status": "RETRYING"},
            {"wait_reason": None},
            {"wait_reason": "MOCK_SCENARIO_PENDING"},
            {"error": "ValueError"},
            {"attempts": False},
            {"retry_count": 1},
            {"last_error": "ValueError"},
        ]:
            with self.subTest(invalid=replacement), self.assertRaises(ValueError):
                checked_step_entries([{**pending[0], **replacement}])
        with self.assertRaises(ValueError):
            finish_step(pending, "INITIAL_BUILD", "PASSED", started + timedelta(seconds=3))
        with self.assertRaises(ValueError):
            finish_step(pending, "INITIAL_BUILD", "CANCELLED", started + timedelta(seconds=3))
