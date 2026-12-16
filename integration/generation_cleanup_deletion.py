import shutil

from app.build_artifact_files import json_artifact, write_artifact_file
from app.database import database
from app.job_cleanup import cleanup_cancelled_jobs
from app.job_deletion import delete_generation_job
from app.models import Job, WebsiteBuild
from integration.generation_deletion_fixtures import GenerationDeletionCase


class GenerationCleanupDeletionCases(GenerationDeletionCase):
    def cancel_and_clean(self):
        self.base_job.status, self.base_job.last_error, self.base_job.data_cleaned = "CANCELLED", "MANUAL_CANCEL", False
        database.session.commit()
        cleanup_cancelled_jobs()
        database.session.refresh(self.base_job)
        self.assertTrue(self.base_job.data_cleaned)
        self.assertFalse(self.initial.exists())

    def test_cancel_cleanup_keeps_start_commit_and_deletion_does_not_restore_it(self):
        directories = []
        for key in ("MOCK_BROWSER_REQUESTS", "MOCK_BROWSER_RESPONSES"):
            path = self.directory / key.lower()
            path.mkdir(mode=0o700)
            self.application.config[key] = str(path)
            directories.append(path)
        identifier = "a" * 32
        write_artifact_file(directories[0] / (identifier + ".json"), json_artifact({"build_id": self.base.id}))
        unrelated = directories[0] / ("b" * 32 + ".json")
        write_artifact_file(unrelated, json_artifact({"build_id": self.base.id + 1000}))
        archive = directories[0] / (identifier + ".original")
        archive.mkdir(mode=0o700)
        self.cancel_and_clean()
        self.assertFalse((directories[0] / (identifier + ".json")).exists())
        self.assertFalse(archive.exists())
        self.assertTrue(unrelated.exists())
        self.assertTrue((self.lead / ".git").is_dir())
        with self.repository.locked() as repository:
            self.assertEqual(repository.reference(f"refs/website-builds/{self.base.id}/start"), self.generation_start)
        identifier, build_id = self.base_job.id, self.base.id
        self.request_deletion(self.base_job)
        delete_generation_job(identifier)
        self.assertIsNone(database.session.get(Job, identifier))
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertEqual((self.lead / "retained.txt").read_bytes(), b"before generation")
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_end)

    def test_already_cleaned_unpublished_initial_generation_with_lost_git_can_be_fully_deleted(self):
        self.cancel_and_clean()
        shutil.rmtree(self.lead / ".git")
        (self.lead / "retained.txt").unlink()
        self.base.review_summary = {"stage": "SOURCE_RESOURCES"}
        database.session.commit()
        identifier, build_id = self.base_job.id, self.base.id
        self.request_deletion(self.base_job)
        delete_generation_job(identifier)
        self.assertIsNone(database.session.get(Job, identifier))
        self.assertIsNone(database.session.get(WebsiteBuild, build_id))
        self.assertFalse(self.lead.exists())

    def test_legacy_missing_git_allows_deleting_the_complete_lead_workspace(self):
        self.cancel_and_clean()
        shutil.rmtree(self.lead / ".git")
        self.base.review_summary = {"stage": "SOURCE_RESOURCES"}
        database.session.commit()
        self.request_deletion(self.base_job)
        delete_generation_job(self.base_job.id)
        self.assertFalse(self.lead.exists())

    def test_missing_git_allows_deletion_when_cleanup_has_not_finished(self):
        self.cancel_and_clean()
        shutil.rmtree(self.lead / ".git")
        self.base.review_summary = {"stage": "SOURCE_RESOURCES"}
        self.base_job.data_cleaned = False
        database.session.commit()
        identifier = self.base.id
        self.request_deletion(self.base_job)
        delete_generation_job(self.base_job.id)
        self.assertIsNone(database.session.get(WebsiteBuild, identifier))
