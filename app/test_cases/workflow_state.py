from app.demo_workflow import retirement_workflow
from app.test_cases.workflow_state_fixtures import WorkflowStateCase

prefix = "/repos/website-organization/bievjucs-websites/actions/"


class WorkflowStateCases(WorkflowStateCase):
    def test_workflow_dispatch_persists_before_exact_post_and_reuses_returned_run_without_second_submission(self):
        self.responses = [{"workflow_run_id": 23}]
        self.deferred(lambda: retirement_workflow(self.payload), "DEMO_WORKFLOW_PENDING")
        self.assertEqual(self.events[0], ("SAVE", "WORKFLOW_REQUESTED", {"dispatch_started_at": "2026-11-12T03:00:00+00:00"}))
        self.assertEqual(self.events[1], ("HTTP", "POST", prefix + "workflows/retire-demo.yml/dispatches"))
        self.assertEqual(
            self.calls[0][2],
            {
                "ref": "main",
                "return_run_details": True,
                "inputs": {
                    "slug": "own-preview",
                    "commit": "b" * 40,
                    "sequence": "7",
                    "operation": "a" * 32,
                    "confirmation": "PURGE:own-preview:7:" + "b" * 40,
                },
            },
        )
        self.assertEqual(self.payload["state"]["workflow_run_id"], 23)
        self.responses = [self.run_response()]
        self.assertIs(retirement_workflow(self.payload), True)
        self.assertEqual([call[0] for call in self.calls], ["POST", "GET"])
        self.assertEqual(self.calls[-1][1], prefix + "runs/23")

    def test_workflow_missing_dispatch_reply_waits_for_registration_without_resubmitting(self):
        for reply in [None, {}, {"workflow_run_id": None}]:
            self.reset()
            self.responses = [reply]
            with self.subTest(reply=reply):
                self.deferred(lambda: retirement_workflow(self.payload), "DEMO_WORKFLOW_PENDING")
                self.responses = [{"workflow_runs": []}]
                self.deferred(lambda: retirement_workflow(self.payload), "DEMO_WORKFLOW_REGISTRATION_PENDING")
                self.assertEqual([call[0] for call in self.calls], ["POST", "GET"])
                self.assertTrue(self.payload["state"]["dispatch_started_at"])
                self.assertNotIn("workflow_run_id", self.payload["state"])

    def test_workflow_registration_recovers_matching_run_before_reading_its_bound_completion(self):
        self.reset({"dispatch_started_at": "2026-11-12T03:00:00+00:00"})
        self.responses = [{"workflow_runs": [self.run_response()]}, self.run_response()]
        self.assertIs(retirement_workflow(self.payload), True)
        self.assertEqual(self.payload["state"]["workflow_run_id"], 23)
        self.assertEqual([call[0] for call in self.calls], ["GET", "GET"])
        self.assertEqual(self.events[1], ("SAVE", "WORKFLOW_IDENTIFIED", {"workflow_run_id": 23}))

    def test_workflow_cancel_is_submitted_once_for_active_owned_run_and_never_dispatches_an_unstarted_run(self):
        self.assertIs(retirement_workflow(self.payload, cancel=True), False)
        self.assertFalse(self.calls or self.events)
        for status in ["queued", "in_progress", "waiting", None]:
            self.reset({"workflow_run_id": 23})
            self.responses = [self.run_response(status=status), None, self.run_response(status=status)]
            with self.subTest(status=status):
                self.deferred(lambda: retirement_workflow(self.payload, cancel=True), "DEMO_WORKFLOW_PENDING")
                self.assertEqual(self.payload["state"]["stage"], "CANCEL_REQUESTED")
                self.deferred(lambda: retirement_workflow(self.payload, cancel=True), "DEMO_WORKFLOW_PENDING")
                self.assertEqual(
                    [(method, path) for method, path, _ in self.calls],
                    [("GET", prefix + "runs/23"), ("POST", prefix + "runs/23/cancel"), ("GET", prefix + "runs/23")],
                )
