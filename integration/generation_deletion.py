from unittest.mock import patch

from app.build_artifact_files import write_artifact_file
from app.database import database
from app.job_deletion import delete_generation_job, delete_requested_jobs
from app.models import Job, UpdateRequest, WebsiteBuild
from integration.generation_deletion_fixtures import GenerationDeletionCase


class ActualGenerationDeletionCases(GenerationDeletionCase):
    def test_generation_deletion_removes_owned_outputs_and_records_without_reset(self):
        identifier, build_id = self.base_job.id, self.base.id
        self.request_deletion(self.base_job)
        with patch("app.lead_git_repository.LeadGitRepository.restore", side_effect=AssertionError("Unexpected reset")):
            delete_generation_job(identifier)
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(Job, identifier))
        self.assertFalse(self.initial.exists())
        self.assertEqual((self.lead / "retained.txt").read_bytes(), b"before generation")
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_end)
            self.assertFalse(repository.command("for-each-ref", f"refs/website-builds/{build_id}/"))
        delete_generation_job(identifier)

    def test_admin_change_deletion_preserves_current_shared_code_without_reset(self):
        build, job, directory, _ = self.change()
        build_id, identifier, update_id = build.id, job.id, build.update_request_id
        baseline = (self.initial / "manifest.json").read_bytes()
        (self.site / "page.tsx").unlink()
        write_artifact_file(self.site / "new.tsx", b"uncommitted change")
        self.request_deletion(job)
        delete_generation_job(identifier)
        self.assertFalse((self.site / "page.tsx").exists())
        self.assertEqual((self.site / "new.tsx").read_bytes(), b"uncommitted change")
        self.assertEqual((self.initial / "manifest.json").read_bytes(), baseline)
        self.assertFalse(directory.exists())
        self.assertIsNotNone(database.session.get(WebsiteBuild, self.base.id))
        self.assertIsNotNone(database.session.get(Job, self.base_job.id))
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(UpdateRequest, update_id))
        self.request_deletion(self.base_job)
        delete_generation_job(self.base_job.id)
        self.assertFalse(self.initial.exists())

    def test_active_older_job_blocks_but_missing_repository_allows_deletion(self):
        build, job, directory, _ = self.change()
        identifier = build.id
        self.base_job.status = "RUNNING"
        database.session.commit()
        self.request_deletion(job, expected=409)
        self.assertIsNone(job.wait_reason)
        self.base_job.status = "FAILED"
        database.session.commit()
        metadata = self.lead / ".git"
        hidden = self.directory / "saved-git"
        metadata.rename(hidden)
        try:
            self.request_deletion(job)
            delete_generation_job(job.id)
            self.assertFalse(directory.exists())
            self.assertIsNone(database.session.get(WebsiteBuild, identifier))
            self.assertEqual((self.site / "page.tsx").read_bytes(), b"changed website")
        finally:
            hidden.rename(metadata)

    def test_deleting_initial_generation_also_removes_following_change_and_shared_form_dependency(self):
        build, job, directory, _ = self.change()
        build.review_summary = {"form_backend_source_build": self.base.id}
        database.session.commit()
        identifiers = self.base.id, build.id, self.base_job.id, job.id
        self.request_deletion(self.base_job)
        self.assertEqual(job.wait_reason, "DELETE_REQUESTED")
        delete_generation_job(self.base_job.id)
        self.assertFalse(directory.exists())
        self.assertFalse(self.initial.exists())
        for model, identifier in zip((WebsiteBuild, WebsiteBuild, Job, Job), identifiers, strict=True):
            self.assertIsNone(database.session.get(model, identifier))

    def test_missing_checkpoint_and_new_work_in_an_older_build_do_not_block_deletion(self):
        build, job, directory, _ = self.change()
        identifier = build.id
        with self.repository.locked() as repository:
            later = repository.snapshot("Later work in older generation")
            repository.point(f"refs/website-builds/{self.base.id}/after/1-4-0", later)
            repository.command("update-ref", "-d", f"refs/website-builds/{build.id}/start")
        self.request_deletion(job)
        delete_generation_job(job.id)
        self.assertFalse(directory.exists())
        self.assertIsNone(database.session.get(WebsiteBuild, identifier))
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), later)
            self.assertEqual(repository.reference(f"refs/website-builds/{self.base.id}/after/1-4-0"), later)

    def test_interruption_after_file_cleanup_can_retry_without_reset(self):
        build, job, directory, _ = self.change()
        identifier, build_id = job.id, build.id
        self.request_deletion(job)
        with patch("app.job_deletion.delete_generation_records", side_effect=OSError("Interrupted deletion")):
            delete_requested_jobs()
        database.session.refresh(job)
        self.assertEqual(job.wait_reason, "DELETE_FAILED")
        self.assertFalse(directory.exists())
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"changed website")
        self.request_deletion(job)
        delete_generation_job(identifier)
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))

    def test_completed_legacy_build_without_checkpoint_is_deleted(self):
        identifier = self.base.id
        self.base.review = {"stage": "PUSHED"}
        database.session.commit()
        with self.repository.locked() as repository:
            repository.command("update-ref", "-d", f"refs/website-builds/{self.base.id}/start")
        self.request_deletion(self.base_job)
        delete_generation_job(self.base_job.id)
        self.assertFalse(self.initial.exists())
        self.assertIsNone(database.session.get(WebsiteBuild, identifier))
