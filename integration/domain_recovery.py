from copy import deepcopy

from app.database import database
from app.domain_completion import record_domain_problem
from app.domain_publishing import publish_domain
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.models import AuditLog, HostingReservation, JobLog
from integration.domain_fixtures import claim_domain, ready_domain
from integration.support import IntegrationCase


class ActualDomainRecoveryCases(IntegrationCase):
    def test_actual_capacity_loss_defers_current_publication_before_external_git_without_replacing_release_or_reservation(self):
        selected = ready_domain(self)
        envelope = claim_domain(self, selected)
        request, active = deepcopy(selected.domain.publish_request), deepcopy(selected.domain.active_publication)
        reservation = (selected.reservation.id, selected.reservation.state, selected.reservation.reserved_bytes)
        selected.server.measurement, selected.server.measured_at = None, None
        database.session.commit()
        self.assertIsNone(self.application.config.get("WEBSITE_GIT_CREDENTIAL_FILE"))
        with self.assertRaises(JobDeferred) as deferred:
            publish_domain(selected.payload)
        self.assertEqual(deferred.exception.reason, "HOSTING_CAPACITY_PENDING")
        self.assertEqual((selected.domain.publish_state, selected.domain.publish_error), ("WAITING_CAPACITY", "HOSTING_CAPACITY_UNAVAILABLE"))
        self.assertEqual(selected.domain.publish_request, request)
        self.assertEqual(selected.domain.active_publication, active)
        self.assertEqual(selected.domain.publish_commit, "c" * 40)
        self.assertEqual((selected.reservation.id, selected.reservation.state, selected.reservation.reserved_bytes), reservation)
        self.assertEqual(database.session.query(HostingReservation).count(), 1)
        self.assertEqual((selected.job.status, selected.job.lease_token), ("RUNNING", envelope["token"]))

    def test_recorded_failures_respect_attempt_threshold_generation_and_worker_lease_without_replacing_release(self):
        selected = ready_domain(self)
        claim_domain(self, selected)
        request, active = deepcopy(selected.domain.publish_request), deepcopy(selected.domain.active_publication)
        for attempts, error, expected in [
            (4, RuntimeError("Own retry"), "WAITING_DEPLOYMENT"),
            (5, RuntimeError("Own final"), "FAILED"),
            (1, JobActionRequired("Own action required"), "FAILED"),
        ]:
            with self.subTest(attempts=attempts, error=type(error).__name__):
                selected.job.attempts = attempts
                database.session.commit()
                record_domain_problem(selected.payload, error)
                self.assertEqual((selected.domain.publish_state, selected.domain.publish_error), (expected, type(error).__name__))
                self.assertEqual(selected.domain.publish_request, request)
                self.assertEqual(selected.domain.active_publication, active)
        before = (selected.domain.publish_state, selected.domain.publish_error)
        counts = (database.session.query(JobLog).count(), database.session.query(AuditLog).count())
        with self.subTest(superseded_generation_cannot_write=True):
            record_domain_problem({**selected.payload, "generation": selected.payload["generation"] + 1}, ValueError("Own stale generation"))
            self.assertEqual((selected.domain.publish_state, selected.domain.publish_error), before)
        with self.subTest(lost_lease_cannot_write=True):
            selected.job.lease_token = "f" * 32
            database.session.commit()
            record_domain_problem(selected.payload, ValueError("Own stale worker"))
            self.assertEqual((selected.domain.publish_state, selected.domain.publish_error), before)
            self.assertEqual(selected.domain.publish_request, request)
            self.assertEqual(selected.domain.active_publication, active)
            self.assertEqual((database.session.query(JobLog).count(), database.session.query(AuditLog).count()), counts)
