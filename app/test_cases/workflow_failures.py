from copy import deepcopy

from app.demo_workflow import retirement_workflow
from app.github_workflow import WorkflowUnavailable
from app.test_cases.workflow_state_fixtures import WorkflowStateCase


class WorkflowFailureCases(WorkflowStateCase):
    def test_workflow_rejected_and_uncertain_dispatch_failures_have_distinct_persisted_retry_state(self):
        for status in [400, 401, 403, 404, 422, 429, None, 500, 503]:
            self.reset()
            self.responses = [WorkflowUnavailable(status)]
            rejected = status in {400, 401, 403, 404, 422, 429}
            with self.subTest(status=status), self.assertRaises(WorkflowUnavailable) as failed:
                retirement_workflow(self.payload)
            self.assertEqual(failed.exception.status, status)
            self.assertEqual(self.events[0][1], "WORKFLOW_REQUESTED")
            self.assertEqual(self.payload["state"]["dispatch_started_at"] is None, rejected)
            self.assertEqual(self.payload["state"]["stage"], f"WORKFLOW_REJECTED_{status}" if rejected else "WORKFLOW_SUBMISSION_UNCERTAIN")
            if not rejected:
                self.responses = [{"workflow_runs": []}]
                self.deferred(lambda: retirement_workflow(self.payload), "DEMO_WORKFLOW_REGISTRATION_PENDING")
                self.assertEqual([call[0] for call in self.calls], ["POST", "GET"])

    def test_workflow_invalid_dispatch_and_stored_ids_never_become_assigned_or_successful(self):
        for value in [True, False, 0, -1, "23", 23.0]:
            self.reset()
            self.responses = [{"workflow_run_id": value}]
            with self.subTest(source="provider", value=value), self.assertRaises(WorkflowUnavailable):
                retirement_workflow(self.payload)
            self.assertNotIn("workflow_run_id", self.payload["state"])
            self.assertTrue(self.payload["state"]["dispatch_started_at"])
            self.reset({"workflow_run_id": value})
            with self.subTest(source="stored", value=value), self.assertRaises(ValueError):
                retirement_workflow(self.payload)
            self.assertFalse(self.calls or self.events)

    def test_workflow_completion_requires_exact_integer_id_operation_event_and_branch(self):
        variants = [
            None,
            [],
            {},
            self.run_response(id=24),
            self.run_response(id=23.0),
            self.run_response(display_title="foreign"),
            self.run_response(event="push"),
            self.run_response(head_branch="other"),
        ]
        for response in variants:
            self.reset({"workflow_run_id": 23})
            original = deepcopy(self.payload)
            self.responses = [response]
            with self.subTest(response=response), self.assertRaises(WorkflowUnavailable):
                retirement_workflow(self.payload)
            self.assertEqual(self.payload, original)
            self.assertEqual(len(self.calls), 1)
        self.reset({"workflow_run_id": 1})
        self.responses = [self.run_response(identifier=True)]
        with self.subTest(response_id=True), self.assertRaises(WorkflowUnavailable):
            retirement_workflow(self.payload)

    def test_workflow_unsuccessful_terminal_run_is_excluded_from_retry_or_returns_cancelled_without_success(self):
        for cancel in [False, True]:
            for conclusion in ["failure", "cancelled", "skipped", "neutral", "timed_out", "action_required", None]:
                self.reset({"workflow_run_id": 23, "dispatch_started_at": "2026-11-12T03:00:00+00:00", "failed_runs": [9]})
                self.responses = [self.run_response(conclusion=conclusion)]
                with self.subTest(cancel=cancel, conclusion=conclusion):
                    if cancel:
                        self.assertIs(retirement_workflow(self.payload, cancel=True), False)
                        self.assertEqual(self.payload["state"]["workflow_run_id"], 23)
                    else:
                        with self.assertRaises(WorkflowUnavailable):
                            retirement_workflow(self.payload)
                        self.assertEqual(self.payload["state"]["failed_runs"], [9, 23])
                        self.assertIsNone(self.payload["state"]["workflow_run_id"])
                        self.assertIsNone(self.payload["state"]["dispatch_started_at"])
                        self.assertEqual(self.payload["state"]["stage"], "WORKFLOW_FAILED")
