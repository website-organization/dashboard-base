from unittest.mock import patch

from app.build_artifact_files import write_artifact_file
from app.database import database
from app.job_deletion import delete_generation_job, delete_requested_jobs
from app.job_deletion_git import deletion_journal
from app.models import Job, UpdateRequest, WebsiteBuild
from app.runner_commands import RunnerCommandError
from integration.generation_deletion_fixtures import GenerationDeletionCase


class ActualGenerationDeletionCases(GenerationDeletionCase):
    def test_generation_deletion_restores_start_and_removes_tracked_and_untracked_outputs_and_records(self):
        identifier, build_id = self.base_job.id, self.base.id
        write_artifact_file(self.lead / ".gitignore", b"ignored/\n")
        ignored = self.lead / "ignored"
        ignored.mkdir(mode=0o700)
        write_artifact_file(ignored / "generated.txt", b"ignored output")
        self.request_deletion(self.base_job)
        delete_generation_job(identifier)
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(Job, identifier))
        self.assertFalse(self.initial.exists())
        self.assertFalse(ignored.exists())
        self.assertEqual((self.lead / "retained.txt").read_bytes(), b"before generation")
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_start)
            self.assertFalse(repository.command("for-each-ref", f"refs/website-builds/{build_id}/"))
        delete_generation_job(identifier)

    def test_admin_change_deletion_restores_shared_code_and_previous_artifacts_without_deleting_generation(self):
        build, job, directory, commit = self.change()
        build_id, identifier, update_id = build.id, job.id, build.update_request_id
        baseline = (self.initial / "manifest.json").read_bytes()
        (self.site / "page.tsx").unlink()
        write_artifact_file(self.site / "new.tsx", b"uncommitted change")
        self.request_deletion(job)
        delete_generation_job(identifier)
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"original website")
        self.assertFalse((self.site / "new.tsx").exists())
        self.assertEqual((self.initial / "manifest.json").read_bytes(), baseline)
        self.assertFalse(directory.exists())
        self.assertIsNotNone(database.session.get(WebsiteBuild, self.base.id))
        self.assertIsNotNone(database.session.get(Job, self.base_job.id))
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertIsNone(database.session.get(UpdateRequest, update_id))
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), commit)
        self.request_deletion(self.base_job)
        delete_generation_job(self.base_job.id)
        self.assertFalse(self.initial.exists())
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_start)

    def test_active_older_job_and_missing_repository_block_before_mutation(self):
        build, job, directory, _ = self.change()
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
            self.request_deletion(job, expected=409)
            self.assertTrue(directory.exists())
            self.assertIsNotNone(database.session.get(WebsiteBuild, build.id))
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
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_start)

    def test_missing_checkpoint_and_new_work_in_an_older_build_fail_without_reset(self):
        build, job, _, commit = self.change()
        with self.repository.locked() as repository:
            later = repository.snapshot("Later work in older generation")
            repository.point(f"refs/website-builds/{self.base.id}/after/1-4-0", later)
        self.request_deletion(job, expected=409)
        with self.repository.locked() as repository:
            repository.command("update-ref", "-d", f"refs/website-builds/{self.base.id}/after/1-4-0")
            repository.command("update-ref", "-d", f"refs/website-builds/{build.id}/start")
        self.request_deletion(job, expected=409)
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"changed website")
        self.assertTrue(commit)

    def test_interruption_after_reset_can_retry_from_git_journal_without_recreating_deleted_state(self):
        build, job, directory, commit = self.change()
        identifier, build_id = job.id, build.id
        self.request_deletion(job)
        with patch("app.job_deletion.delete_generation_records", side_effect=OSError("Interrupted after reset")):
            delete_requested_jobs()
        database.session.refresh(job)
        self.assertEqual(job.wait_reason, "DELETE_FAILED")
        self.assertFalse(directory.exists())
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"original website")
        self.assertTrue(deletion_journal(self.repository, build_id).exists())
        self.request_deletion(job)
        delete_generation_job(identifier)
        self.assertFalse(deletion_journal(self.repository, build_id).exists())
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), commit)

    def test_failed_reset_keeps_database_records_and_checkpoint_for_retry(self):
        build, job, directory, _ = self.change()
        self.request_deletion(job)
        with patch("app.job_deletion_git.LeadGitRepository.restore", side_effect=RunnerCommandError("Git failed")):
            delete_requested_jobs()
        database.session.refresh(job)
        self.assertEqual(job.wait_reason, "DELETE_FAILED")
        self.assertTrue(directory.exists())
        self.assertIsNotNone(database.session.get(WebsiteBuild, build.id))
        self.request_deletion(job)
        delete_generation_job(job.id)
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"original website")

    def test_completed_legacy_build_without_checkpoint_is_not_silently_deleted(self):
        self.base.review = {"stage": "PUSHED"}
        database.session.commit()
        with self.repository.locked() as repository:
            repository.command("update-ref", "-d", f"refs/website-builds/{self.base.id}/start")
        self.request_deletion(self.base_job, expected=409)
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"original website")
        self.assertIsNotNone(database.session.get(WebsiteBuild, self.base.id))
