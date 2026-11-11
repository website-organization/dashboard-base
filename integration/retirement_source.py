import shutil
from datetime import UTC, datetime, timedelta

from flask import g

from app.build_progress import JobLeaseLost
from app.database import database
from app.demo_retirement import DemoRetirementChanged, retirement_guard, save_retirement
from app.demo_source_cleanup import delete_expired_source
from app.models import Domain, Job
from integration.retirement_fixtures import claimed_cleanup, local_source_repository
from integration.support import IntegrationCase


class ActualRetirementSourceCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = claimed_cleanup(self)
        self.repository = local_source_repository(self, self.selected.preview.customer.slug)

    def test_actual_git_source_deletion_is_scoped_and_idempotent(self):
        selected, repository = self.selected, self.repository
        shared = repository.git(repository.remote, "rev-parse", "main:shared/keep.txt")
        foreign = repository.git(repository.remote, "rev-parse", "main:all_websites/own-unrelated/index.html")
        shutil.rmtree(selected.preview.root / selected.preview.customer.slug)
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            payload = save_retirement("HOSTING_REMOVED")
            commit = delete_expired_source(payload)
            self.assertNotEqual(commit, repository.before)
            self.assertEqual(delete_expired_source(payload), commit)
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main"), commit)
        self.assertEqual(repository.git(repository.remote, "ls-tree", "main", "--", "all_websites/" + selected.preview.customer.slug), "")
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main:shared/keep.txt"), shared)
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main:all_websites/own-unrelated/index.html"), foreign)

    def test_live_customer_preserves_git_source_and_existing_production_bytes(self):
        selected, repository = self.selected, self.repository
        selected.preview.customer.live = True
        database.session.commit()
        production = self.directory / "production"
        production.mkdir()
        entry = production / "index.html"
        entry.write_bytes(b"Own live version must remain")
        self.application.config["WEBSITE_PRODUCTION_STORAGE_DIRECTORY"] = str(production)
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            with self.assertRaises(DemoRetirementChanged):
                delete_expired_source(selected.payload)
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main"), repository.before)
        self.assertTrue(repository.git(repository.remote, "ls-tree", "main", "--", "all_websites/" + selected.preview.customer.slug))
        self.assertEqual(entry.read_bytes(), b"Own live version must remain")

    def test_active_domain_preserves_source_even_if_live_flag_is_not_set(self):
        selected = self.selected
        database.session.add(
            Domain(customer_id=selected.preview.customer.id, hostname="own-domain.example.org", active_publication=dict(selected.preview.publication))
        )
        database.session.commit()
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            with self.assertRaises(DemoRetirementChanged):
                delete_expired_source(selected.payload)
        self.assertEqual(self.repository.git(self.repository.remote, "rev-parse", "main"), self.repository.before)

    def test_retirement_guard_rolls_back_partial_state_and_rejects_changed_version(self):
        selected = self.selected
        original = selected.preview.customer.preview_status
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            with self.assertRaisesRegex(ValueError, "Own failure"), retirement_guard(selected.payload):
                selected.preview.customer.preview_status = "EXPIRED"
                database.session.flush()
                raise ValueError("Own failure")
        self.assertEqual(selected.preview.customer.preview_status, original)
        changed = {**selected.payload, "publication": {**selected.payload["publication"], "sequence": 2}}
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            with self.assertRaises(DemoRetirementChanged), retirement_guard(changed):
                self.fail("Changed preview version entered retirement guard")

    def test_expired_worker_cannot_save_progress_or_push_source_deletion(self):
        selected = self.selected
        job = database.session.get(Job, selected.job_id)
        original = dict(job.payload)
        job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.application.test_request_context():
            g.job_envelope = selected.envelope
            with self.assertRaises(JobLeaseLost):
                save_retirement("SOURCE_REMOVED")
            database.session.rollback()
            with self.assertRaises(JobLeaseLost):
                delete_expired_source(selected.payload)
        self.assertEqual(database.session.get(Job, selected.job_id).payload, original)
        self.assertEqual(self.repository.git(self.repository.remote, "rev-parse", "main"), self.repository.before)
