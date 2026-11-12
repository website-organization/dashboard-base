import json
import shutil
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import g

from app.build_progress import JobLeaseLost
from app.database import database
from app.demo_cleanup import retire_demo
from app.models import Customer, Job
from app.website_publication import PublicationUnavailable
from integration.retirement_fixtures import claimed_cleanup, local_source_repository
from integration.support import IntegrationCase


class ActualRetirementCoordinatorCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = claimed_cleanup(self)
        self.customer_id = self.selected.preview.customer.id
        self.original_status = self.selected.preview.customer.preview_status
        self.original_bytes = (self.selected.preview.release / "index.html").read_bytes()

    def completed_workflow(self):
        job = database.session.get(Job, self.selected.job_id)
        job.payload = {
            **job.payload,
            "state": {
                **job.payload["state"],
                "stage": "WORKFLOW_SUBMITTED",
                "workflow_run_id": 123,
                "dispatch_started_at": datetime.now(UTC).isoformat(),
            },
        }
        database.session.commit()
        return {
            "id": 123,
            "display_title": "Retire demo " + self.selected.payload["operation"],
            "event": "workflow_dispatch",
            "head_branch": "main",
            "status": "completed",
            "conclusion": "success",
        }

    def execute(self):
        with self.application.test_request_context():
            g.job_envelope = self.selected.envelope
            retire_demo(self.selected.payload)

    def stage(self):
        return database.session.get(Job, self.selected.job_id).payload["state"]["stage"]

    def assert_customer_not_retired(self):
        customer = database.session.get(Customer, self.customer_id)
        self.assertIsNone(customer.demo_retired_at)
        self.assertEqual(customer.preview_status, self.original_status)

    def test_revoked_admin_before_dispatch_supersedes_without_contacting_workflow_or_removing_files(self):
        self.selected.preview.admin.role = "RETIRED_TEST"
        database.session.commit()
        with patch("app.demo_workflow.workflow_request") as transport:
            self.execute()
        transport.assert_not_called()
        self.assertEqual(self.stage(), "SUPERSEDED")
        self.assertEqual((self.selected.preview.release / "index.html").read_bytes(), self.original_bytes)
        self.assert_customer_not_retired()

    def test_changed_version_after_completed_workflow_is_preserved_and_superseded(self):
        response = self.completed_workflow()
        preview = self.selected.preview

        def completed(method, path):
            self.assertEqual((method, path), ("GET", "/repos/website-organization/bievjucs-websites/actions/runs/123"))
            release = preview.release.parent / ("000000000002-" + "b" * 40)
            release.mkdir()
            (release / "index.html").write_bytes(b"Own newer version must remain")
            metadata = json.loads((preview.release / ".website-release.json").read_text())
            (release / ".website-release.json").write_text(json.dumps({**metadata, "commit": "b" * 40, "sequence": 2}))
            current = preview.root / preview.customer.slug / "current"
            current.unlink()
            current.symlink_to("releases/" + release.name)
            return response

        with patch("app.demo_workflow.workflow_request", side_effect=completed):
            self.execute()
        self.assertEqual(self.stage(), "SUPERSEDED_AFTER_HOSTING")
        self.assertEqual((preview.root / preview.customer.slug / "current/index.html").read_bytes(), b"Own newer version must remain")
        self.assertEqual((preview.release / "index.html").read_bytes(), self.original_bytes)
        self.assert_customer_not_retired()

    def test_provider_success_without_actual_deletion_never_retires_customer_or_deletes_source(self):
        response = self.completed_workflow()
        original = self.stage()
        with patch("app.demo_workflow.workflow_request", return_value=response), self.assertRaisesRegex(PublicationUnavailable, "nicht entfernt"):
            self.execute()
        self.assertEqual(self.stage(), original)
        self.assertEqual((self.selected.preview.release / "index.html").read_bytes(), self.original_bytes)
        self.assert_customer_not_retired()

    def test_completed_actual_local_removal_and_git_cleanup_are_retry_safe(self):
        repository = local_source_repository(self, self.selected.preview.customer.slug)
        response = self.completed_workflow()
        foreign = repository.git(repository.remote, "rev-parse", "main:all_websites/own-unrelated/index.html")
        shared = repository.git(repository.remote, "rev-parse", "main:shared/keep.txt")
        shutil.rmtree(self.selected.preview.root / self.selected.preview.customer.slug)
        with patch("app.demo_workflow.workflow_request", return_value=response):
            self.execute()
            customer = database.session.get(Customer, self.customer_id)
            retired = customer.demo_retired_at
            commit = repository.git(repository.remote, "rev-parse", "main")
            self.assertEqual((self.stage(), customer.preview_status), ("RETIRED", "RETIRED"))
            self.assertIsNotNone(retired)
            self.assertNotEqual(commit, repository.before)
            self.assertEqual(database.session.get(Job, self.selected.job_id).payload["state"]["source_commit"], commit)
            self.execute()
        self.assertEqual(database.session.get(Customer, self.customer_id).demo_retired_at, retired)
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main"), commit)
        self.assertEqual(
            repository.git(repository.remote, "ls-tree", "main", "--", "all_websites/" + self.selected.payload["publication"]["slug"]), ""
        )
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main:all_websites/own-unrelated/index.html"), foreign)
        self.assertEqual(repository.git(repository.remote, "rev-parse", "main:shared/keep.txt"), shared)

    def test_expired_lease_after_workflow_cannot_finalize_retirement(self):
        response = self.completed_workflow()
        original = self.stage()
        shutil.rmtree(self.selected.preview.root / self.selected.preview.customer.slug)

        def completed(method, path):
            self.assertEqual((method, path), ("GET", "/repos/website-organization/bievjucs-websites/actions/runs/123"))
            job = database.session.get(Job, self.selected.job_id)
            job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
            database.session.commit()
            return response

        with patch("app.demo_workflow.workflow_request", side_effect=completed) as transport, self.assertRaises(JobLeaseLost):
            self.execute()
        transport.assert_called_once()
        self.assertEqual(self.stage(), original)
        self.assert_customer_not_retired()
