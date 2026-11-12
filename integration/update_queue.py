from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import g
from sqlalchemy import text

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred
from app.models import Job, JobLog, WebsiteBuild
from app.queue import claim, enqueue
from app.update_context import UpdateAuthorizationError
from app.update_queue import UpdateUnavailable, prepare_update, update_lock, update_request
from app.website_updates import update_problem
from integration.update_queue_fixtures import UpdateQueueCase


class ActualUpdateQueueCases(UpdateQueueCase):
    def test_exact_payload_and_unchanged_authorization_precede_build_creation_and_resume(self):
        request = self.request()
        payload = {"update_request_id": request.id}
        for value in [
            None,
            [],
            {},
            {"update_request_id": True},
            {"update_request_id": 1.0},
            {"update_request_id": 0},
            {"update_request_id": 2147483648},
            {"update_request_id": request.id, "customer_id": self.other.id},
            {"update_request_id": request.id + 1},
        ]:
            with self.subTest(invalid_payload=value), self.assertRaises(UpdateAuthorizationError):
                update_request(value)
        with self.subTest(tampered_content=True):
            request.content = "Own content changed after submission"
            database.session.commit()
            with self.assertRaises(UpdateAuthorizationError):
                prepare_update(payload)
            database.session.rollback()
            self.assertEqual(database.session.query(WebsiteBuild).filter_by(update_request_id=request.id).count(), 0)
            request.content = "Own isolated change 1"
            database.session.commit()
        with self.subTest(first_prepare_and_idempotent_resume=True):
            identifier = prepare_update(payload)
            started = request.started_at
            self.assertEqual((request.status, request.last_error), ("BUILDING", None))
            self.assertEqual(prepare_update(payload), identifier)
            self.assertEqual(request.started_at, started)
            self.assertEqual(database.session.query(WebsiteBuild).filter_by(update_request_id=request.id).count(), 1)
            self.assertEqual(database.session.get(WebsiteBuild, identifier).customer_id, self.customer.id)
        for status in ["WAITING_REPLY", "ANSWERED"]:
            with self.subTest(waiting_state=status):
                request.status = status
                database.session.commit()
                self.assertIsNone(prepare_update(payload))
                self.assertEqual(request.status, status)

    def test_per_customer_sequence_completed_build_and_two_hour_boundary_use_real_rows(self):
        first, second, foreign = self.request(), self.request(2), self.request(3, self.other)
        with self.subTest(previous_own_pending_blocks_without_build=True):
            with self.assertRaisesRegex(JobDeferred, "UPDATE_ORDER_PENDING"):
                prepare_update({"update_request_id": second.id})
            self.assertEqual(database.session.query(WebsiteBuild).filter_by(update_request_id=second.id).count(), 0)
            self.assertEqual(second.status, "PENDING")
        with self.subTest(other_customer_proceeds=True):
            self.assertIsNotNone(prepare_update({"update_request_id": foreign.id}))
            self.assertEqual(first.status, "PENDING")
        first.status = "PUSHED"
        database.session.commit()
        now = datetime(2026, 11, 12, 12, tzinfo=UTC)
        for difference in [-1, 0, 1]:
            with self.subTest(two_hours_microsecond_offset=difference):
                second.started_at = now - timedelta(hours=2, microseconds=difference)
                second.status = "PENDING"
                database.session.commit()
                with patch("app.update_queue.datetime") as clock:
                    clock.now.return_value = now
                    if difference > 0:
                        with self.assertRaises(UpdateUnavailable):
                            prepare_update({"update_request_id": second.id})
                        database.session.rollback()
                        self.assertEqual(second.status, "PENDING")
                        continue
                    identifier = prepare_update({"update_request_id": second.id})
                build = database.session.get(WebsiteBuild, identifier)
                self.assertEqual((build.customer_id, second.status), (self.customer.id, "BUILDING"))
        for status in ["PUSHED", "UNCHANGED"]:
            with self.subTest(completed_build=status):
                build.status, second.status = status, "PENDING"
                database.session.commit()
                self.assertIsNone(prepare_update({"update_request_id": second.id}))
                self.assertEqual(second.status, status)

    def test_actual_advisory_lock_blocks_same_customer_allows_other_and_releases_after_exception(self):
        identifier = self.customer.target_id
        with database.engine.connect() as connection:
            self.assertTrue(connection.scalar(text("SELECT pg_try_advisory_lock(805126, :id)"), {"id": identifier}))
            connection.commit()
            with self.subTest(same_customer_blocked=True), self.assertRaisesRegex(JobDeferred, "UPDATE_BUSY"), update_lock(identifier):
                self.fail("Held actual PostgreSQL lock was ignored")
            with self.subTest(other_customer_unblocked=True), update_lock(self.other.target_id):
                self.assertTrue(connection.scalar(text("SELECT pg_advisory_unlock(805126, :id)"), {"id": identifier}))
                connection.commit()
            with (
                self.subTest(exception_releases_lock=True),
                self.assertRaisesRegex(RuntimeError, "Own controlled failure"),
                update_lock(identifier),
            ):
                raise RuntimeError("Own controlled failure")
            self.assertTrue(connection.scalar(text("SELECT pg_try_advisory_lock(805126, :id)"), {"id": identifier}))
            self.assertTrue(connection.scalar(text("SELECT pg_advisory_unlock(805126, :id)"), {"id": identifier}))
            connection.commit()

    def test_failure_classification_and_lost_worker_lease_preserve_unauthorized_state(self):
        request = self.request()
        payload = {"update_request_id": request.id}
        identifier = enqueue("UPDATE", "own-update-failure", payload)
        database.session.commit()
        envelope = claim()
        self.assertEqual(envelope["id"], identifier)
        g.job_envelope = envelope
        for attempts, error, expected in [
            (4, RuntimeError("Own retry"), "PENDING"),
            (5, RuntimeError("Own final"), "FAILED"),
            (1, JobActionRequired("Own action"), "FAILED"),
        ]:
            with self.subTest(attempts=attempts, error=type(error).__name__):
                database.session.get(Job, identifier).attempts = attempts
                database.session.commit()
                update_problem(payload, error)
                self.assertEqual((request.status, request.last_error), (expected, type(error).__name__))
                self.assertEqual(database.session.query(JobLog).order_by(JobLog.id.desc()).first().event, "UPDATE:FAILED:" + type(error).__name__)
        before = (request.status, request.last_error, database.session.query(JobLog).count())
        database.session.get(Job, identifier).lease_token = "f" * 32
        database.session.commit()
        with self.subTest(lost_lease_cannot_commit=True):
            update_problem(payload, RuntimeError("Own stale worker"))
            self.assertEqual((request.status, request.last_error, database.session.query(JobLog).count()), before)
        g.pop("job_envelope")
