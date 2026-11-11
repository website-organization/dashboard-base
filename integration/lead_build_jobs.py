from types import SimpleNamespace

from flask import g

from app.build_progress import BuildProgress
from app.database import database
from app.job_history import cancel_job
from app.models import Customer, Job, JobAttempt, WebsiteBuild
from app.queue import claim, enqueue, finish
from integration.fixtures import approved_customer
from integration.lead_fixtures import LeadWorkflowCase


class ActualLeadBuildJobCases(LeadWorkflowCase):
    def prepared(self):
        self.assertEqual(self.decide(self.first).status_code, 200)
        customer = database.session.query(Customer).filter_by(target_id=self.first.id).one()
        build = database.session.query(WebsiteBuild).filter_by(customer_id=customer.id).one()
        envelope = claim()
        self.assertEqual(envelope["kind"], "BUILD")
        g.job_envelope = envelope
        try:
            progress = BuildProgress({"build_id": build.id})
            progress.complete("a" * 40, "b" * 40)
        finally:
            g.pop("job_envelope", None)
        return SimpleNamespace(customer=customer, build=build, job=database.session.get(Job, envelope["id"]), envelope=envelope)

    def test_revocation_cancels_only_own_active_work_preserves_stored_result_and_attempt_history(self):
        selected = self.prepared()
        other = approved_customer(9)
        foreign_id = enqueue(
            "BUILD", "initial-build:" + other.id, {"build_id": database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one().id}
        )
        own_mail = enqueue("MAIL", "preview-mail:" + selected.customer.id, {"template": "PREVIEW", "customer_id": selected.customer.id})
        selected.customer.live = True
        database.session.commit()
        review = dict(selected.build.review)
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        preview = database.session.query(Job).filter_by(deduplication_key="preview-build:" + str(selected.build.id)).one()
        for job in [selected.job, preview, database.session.get(Job, own_mail)]:
            self.assertEqual((job.status, job.last_error, job.lease_token), ("CANCELLED", "LEAD_DECISION_REVOKED", None))
        self.assertEqual(database.session.get(Job, foreign_id).status, "PENDING")
        self.assertEqual((selected.build.status, selected.build.commit_sha, selected.build.review), ("PUSHED", "a" * 40, review))
        self.assertTrue(selected.customer.live)
        attempt = database.session.query(JobAttempt).filter_by(job_id=selected.job.id).one()
        self.assertEqual((attempt.result, attempt.error), ("CANCELLED", "LEAD_DECISION_REVOKED"))
        self.assertIsNotNone(attempt.ended_at)

    def test_restored_same_brief_reuses_result_rotates_attempt_and_preserves_cancelled_history(self):
        selected = self.prepared()
        token = selected.build.review["token"]
        original = dict(selected.build.review)
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        self.assertEqual(self.decide(self.first).status_code, 200)
        self.assertEqual(selected.job.status, "PENDING")
        self.assertEqual(selected.job.payload, {"build_id": selected.build.id})
        self.assertEqual(selected.build.review, original)
        self.assertEqual(selected.build.review["token"], token)
        self.assertEqual(database.session.query(WebsiteBuild).filter_by(customer_id=selected.customer.id).count(), 1)
        envelope = claim()
        self.assertEqual(envelope["id"], selected.job.id)
        self.assertNotEqual(envelope["token"], selected.envelope["token"])
        finish(envelope)
        attempts = database.session.query(JobAttempt).filter_by(job_id=selected.job.id).order_by(JobAttempt.number).all()
        self.assertEqual([(item.number, item.result) for item in attempts], [(1, "CANCELLED"), (2, "DONE")])

    def test_changed_source_after_revocation_creates_new_build_without_overwriting_old_result(self):
        selected = self.prepared()
        original = dict(selected.build.review)
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        self.first.url = "https://example.org/own-changed-source"
        database.session.commit()
        self.assertEqual(self.decide(self.first).status_code, 200)
        builds = database.session.query(WebsiteBuild).filter_by(customer_id=selected.customer.id).order_by(WebsiteBuild.id).all()
        self.assertEqual(len(builds), 2)
        self.assertEqual((builds[0].status, builds[0].commit_sha, builds[0].review), ("PUSHED", "a" * 40, original))
        self.assertEqual(builds[1].status, "PENDING")
        self.assertEqual(selected.job.payload, {"build_id": builds[1].id})
        self.assertEqual(selected.job.status, "PENDING")
        self.assertEqual(selected.customer.preview_status, "PENDING")

    def test_user_cancelled_build_is_not_automatically_requeued_by_new_consent(self):
        selected = self.prepared()
        cancel_job(selected.job, "OWN_MANUAL_STOP")
        database.session.commit()
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        self.assertEqual(self.decide(self.first).status_code, 200)
        self.assertEqual((selected.job.status, selected.job.last_error), ("CANCELLED", "OWN_MANUAL_STOP"))
        self.assertEqual((selected.build.status, selected.build.commit_sha), ("PUSHED", "a" * 40))

    def test_previously_done_build_is_preserved_without_duplicate_initial_work(self):
        selected = self.prepared()
        finish(selected.envelope)
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        self.assertEqual(self.decide(self.first).status_code, 200)
        self.assertEqual(selected.job.status, "DONE")
        self.assertEqual(database.session.query(Job).filter_by(deduplication_key="initial-build:" + selected.customer.id).count(), 1)
        self.assertEqual(database.session.query(JobAttempt).filter_by(job_id=selected.job.id).one().result, "DONE")
