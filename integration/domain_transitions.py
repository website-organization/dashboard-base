from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.build_progress import JobLeaseLost
from app.database import database
from app.domain_progress import DomainSuperseded, domain_lock, publication_context, publication_guard
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.models import AuditLog, JobAttempt, JobLog
from app.queue import finish
from integration.domain_fixtures import claim_domain, ready_domain
from integration.support import IntegrationCase


class ActualDomainTransitionCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)

    def test_guard_commits_only_complete_work_and_rolls_back_on_error_or_lost_lease(self):
        selected = self.selected
        envelope = claim_domain(self, selected)
        original = selected.domain.publish_state
        with self.assertRaisesRegex(RuntimeError, "Own guarded failure"), publication_guard(selected.payload) as (_, domain, _):
            domain.publish_state = "VERIFYING"
            raise RuntimeError("Own guarded failure")
        self.assertEqual(selected.domain.publish_state, original)
        with publication_guard(selected.payload) as (_, domain, _):
            domain.publish_state = "VERIFYING"
        self.assertEqual(selected.domain.publish_state, "VERIFYING")
        selected.job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.assertRaises(JobLeaseLost), publication_guard(selected.payload):
            self.fail("Expired worker must not enter protected writes")
        self.assertEqual(selected.domain.publish_state, "VERIFYING")
        self.assertEqual(selected.job.lease_token, envelope["token"])

    def test_old_generation_cannot_enter_guard_and_actual_domain_lock_is_exclusive(self):
        selected = self.selected
        with self.assertRaises(DomainSuperseded):
            publication_context({**selected.payload, "generation": selected.payload["generation"] + 1})
        database.session.rollback()
        with domain_lock(selected.domain.id):
            with self.assertRaises(JobDeferred) as failure, domain_lock(selected.domain.id):
                self.fail("Concurrent domain writer must wait")
            self.assertEqual(failure.exception.reason, "DOMAIN_BUSY")
        with domain_lock(selected.domain.id):
            self.assertEqual(selected.domain.publish_generation, selected.payload["generation"])

    def test_failed_domain_retry_preserves_exact_artifact_and_previous_attempt(self):
        selected = self.selected
        envelope = claim_domain(self, selected)
        finish(envelope, JobActionRequired("Own isolated deployment failure"))
        previous_request = deepcopy(selected.domain.publish_request)
        selected.domain.publish_state, selected.domain.publish_error = "FAILED", "OwnFailure"
        database.session.commit()
        response = selected.preview.admin_client.post(f"/api/jobs/{selected.job.id}/retry", headers={"X-CSRF-Token": selected.preview.admin_csrf})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((selected.job.status, selected.job.attempts), ("PENDING", 0))
        self.assertEqual((selected.domain.publish_state, selected.domain.publish_error), ("QUEUED", None))
        self.assertEqual(selected.domain.publish_request["artifact"], previous_request["artifact"])
        self.assertEqual(selected.domain.publish_request["capacity"], previous_request["capacity"])
        self.assertNotEqual(selected.domain.publish_request["started_at"], previous_request["started_at"])
        self.assertEqual(database.session.query(JobAttempt).filter_by(job_id=selected.job.id).one().result, "FAILED")
        self.assertEqual(database.session.query(JobLog).filter_by(job_id=selected.job.id, event="PUBLISH:RETRY_REQUESTED").count(), 1)

    def test_superseded_domain_retry_cannot_reset_current_state_or_add_audit(self):
        selected = self.selected
        envelope = claim_domain(self, selected)
        finish(envelope, JobActionRequired("Own superseded failure"))
        selected.domain.publish_generation += 1
        selected.domain.publish_state = "WAITING_DEPLOYMENT"
        database.session.commit()
        before = deepcopy(selected.domain.publish_request)
        response = selected.preview.admin_client.post(f"/api/jobs/{selected.job.id}/retry", headers={"X-CSRF-Token": selected.preview.admin_csrf})
        self.assertEqual(response.status_code, 409)
        self.assertEqual((selected.job.status, selected.job.attempts), ("FAILED", 1))
        self.assertEqual(selected.domain.publish_request, before)
        self.assertEqual(selected.domain.publish_state, "WAITING_DEPLOYMENT")
        self.assertEqual(database.session.query(AuditLog).filter_by(action="RETRY_JOB").count(), 0)
