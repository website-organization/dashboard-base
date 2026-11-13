import json
from datetime import UTC, datetime

from app.database import database
from app.interactive_browser import finish_requested_browser
from app.interactive_definition import interactive_control
from app.interactive_portal import accept_interactive_version, configure_interactive_domain, order_interactive_case, request_interactive_update
from app.interactive_runtime import finish_interactive_branch
from app.job_deferred import JobDeferred
from app.mock_browser_failures import BrowserStepFailure
from app.mock_run_reset import close_browser_tasks
from app.models import CustomerOrder, Domain, MockBrowserTask, PortalRequest, UpdateRequest
from integration.interactive_browser_fixtures import InteractiveBrowserCase


class InteractiveBrowserObservationCases(InteractiveBrowserCase):
    def test_stored_acceptance_cannot_advance_past_its_requested_pending_browser_proof(self):
        self.acceptance()
        task = self.pending("accept", "INITIAL_ACCEPT")
        with self.assertRaises(JobDeferred):
            accept_interactive_version(self.case)
        self.assertEqual((self.case.stage, task.status), ("INITIAL_ACCEPT", "PENDING"))

    def test_stored_order_cannot_advance_past_its_requested_pending_browser_proof(self):
        database.session.add(CustomerOrder(customer_id=self.customer.id, billing={}, terms_version="own-1", terms_text="Own terms"))
        database.session.commit()
        task = self.pending("order", "ORDER")
        with self.assertRaises(JobDeferred):
            order_interactive_case(self.case)
        self.assertEqual((self.case.stage, task.status), ("ORDER", "PENDING"))

    def test_ready_domain_cannot_advance_past_its_requested_pending_browser_proof(self):
        database.session.add(
            Domain(
                customer_id=self.customer.id,
                hostname="live-" + self.case.slug + ".bievjucs-websites.de",
                dns_ready=True,
                dns_checked_at=datetime.now(UTC),
            )
        )
        database.session.commit()
        task = self.pending("domain", "DOMAIN")
        with self.assertRaises(JobDeferred):
            configure_interactive_domain(self.case)
        self.assertEqual((self.case.stage, task.status), ("DOMAIN", "PENDING"))

    def test_stored_prompt_cannot_advance_past_its_requested_pending_browser_proof(self):
        update = UpdateRequest(customer_id=self.customer.id, message_id="own-observed-prompt", content="Own submitted prompt")
        database.session.add(update)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=self.customer.id, update_request_id=update.id, request_key="a" * 32, prompt=update.content, content_sha256="b" * 64
            )
        )
        database.session.commit()
        task = self.pending("update", "UPDATE")
        with self.assertRaises(JobDeferred):
            request_interactive_update(self.case)
        self.assertEqual((self.case.stage, task.status), ("UPDATE", "PENDING"))

    def test_completed_native_responses_are_validated_and_retained_for_all_business_operations_before_cleanup(self):
        for operation, stage in [("accept", "INITIAL_ACCEPT"), ("order", "ORDER"), ("domain", "DOMAIN"), ("update", "UPDATE")]:
            with self.subTest(operation=operation):
                task = self.pending(operation, stage)
                proof = self.response(task)
                finish_requested_browser(self.case, operation, self.selected)
                self.assertEqual((task.status, task.proof), ("PASSED", proof))
                self.assertEqual(self.case.stage, stage)
        close_browser_tasks(self.case.id)
        report = self.admin_client.get(f"/api/interactive-tests/runs/{self.run.id}/report")
        self.assertEqual(report.status_code, 200)
        self.assertEqual([task["status"] for task in report.json["browser_checks"]], ["PASSED"] * 4)
        self.assertEqual(len(report.json["run"]["screenshots"]), 4)
        self.case.stage = "COMPLETE"
        database.session.commit()
        self.assertFalse(finish_interactive_branch(self.run, self.case))
        self.assertEqual(interactive_control(self.run.report)["status"], "PASSED")

    def test_worker_cannot_report_branch_success_with_unconsumed_browser_proof(self):
        task = self.pending("accept", "COMPLETE")
        self.advance_interactive(self.run)
        control = interactive_control(self.run.report)
        self.assertEqual(control["status"], "FAILED")
        self.assertEqual(task.status, "PENDING")
        self.assertFalse(any(event["event"] == "BRANCH_PASSED" for event in control["events"]))
        self.assertIn("Browsernachweise", control["events"][-1]["error"])

    def test_failed_native_acceptance_is_not_hidden_by_already_stored_customer_acceptance(self):
        self.acceptance()
        task = self.pending("accept", "INITIAL_ACCEPT")
        proof = self.response(task)
        proof.update(status="FAILED", checks=[], images=[], error="OWN_NATIVE_ACCEPTANCE_FAILED")
        path = self.directory / "responses" / (task.id + ".json")
        path.write_text(json.dumps(proof))
        with self.assertRaises(BrowserStepFailure) as failure:
            accept_interactive_version(self.case)
        self.assertEqual(failure.exception.code, "OWN_NATIVE_ACCEPTANCE_FAILED")
        self.assertEqual((self.case.stage, task.status), ("INITIAL_ACCEPT", "FAILED"))

    def test_manual_decision_without_requested_browser_task_does_not_create_an_automatic_action(self):
        for operation in ["accept", "order", "domain", "update"]:
            finish_requested_browser(self.case, operation, self.selected)
        self.assertEqual(database.session.query(MockBrowserTask).count(), 0)
        self.assertEqual(list((self.directory / "requests").glob("*.json")), [])

    def test_old_version_task_cannot_block_or_satisfy_a_different_current_manual_version(self):
        task = self.pending("accept", "INITIAL_ACCEPT")
        current = {**self.selected, "publication": {**self.selected["publication"], "sequence": 2}}
        finish_requested_browser(self.case, "accept", current)
        self.assertEqual(task.status, "PENDING")
        self.assertEqual(database.session.query(MockBrowserTask).count(), 1)
        self.assertEqual(self.case.stage, "INITIAL_ACCEPT")
