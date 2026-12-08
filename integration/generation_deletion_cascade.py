from unittest.mock import patch

from app.build_artifact_files import write_artifact_file
from app.database import database
from app.job_deletion import delete_generation_job, delete_requested_jobs
from app.models import Job, UpdateRequest, WebsiteBuild
from integration.generation_deletion_fixtures import GenerationDeletionCase


class GenerationDeletionCascadeCases(GenerationDeletionCase):
    def test_queued_following_change_without_a_build_is_cancelled_and_removed(self):
        request = UpdateRequest(customer_id=self.owner.id, message_id="queued-cascade", content="Queued change")
        database.session.add(request)
        database.session.flush()
        job = Job(kind="UPDATE", status="PENDING", deduplication_key="queued-cascade", payload={"update_request_id": request.id})
        database.session.add(job)
        database.session.commit()
        job_id, request_id = job.id, request.id
        self.request_deletion(self.base_job)
        self.assertEqual(job.status, "CANCELLED")
        delete_generation_job(self.base_job.id)
        self.assertIsNone(database.session.get(Job, job_id))
        self.assertIsNone(database.session.get(UpdateRequest, request_id))
        self.assertFalse(self.initial.exists())

    def chain(self):
        first = self.change()
        database.session.get(UpdateRequest, first[0].update_request_id).message_id = "own-first-cascade-change"
        database.session.commit()
        second = self.change()
        write_artifact_file(self.site / "page.tsx", b"second change")
        with self.repository.locked() as repository:
            end = repository.snapshot("Second change")
            repository.point(f"refs/website-builds/{second[0].id}/after/1-2-1", end)
        return first, second

    def test_deleting_change_removes_all_following_changes_and_restores_the_original_website(self):
        first, second = self.chain()
        ids = [(entry[0].id, entry[1].id, entry[0].update_request_id) for entry in (first, second)]
        self.request_deletion(first[1])
        delete_generation_job(first[1].id)
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"original website")
        self.assertIsNotNone(database.session.get(WebsiteBuild, self.base.id))
        self.assertIsNotNone(database.session.get(Job, self.base_job.id))
        for build_id, job_id, update_id in ids:
            self.assertIsNone(database.session.get(WebsiteBuild, build_id))
            self.assertIsNone(database.session.get(Job, job_id))
            self.assertIsNone(database.session.get(UpdateRequest, update_id))
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), first[3])

    def test_active_following_jobs_are_cancelled_before_deletion(self):
        first, second = self.chain()
        first[1].status, second[1].status = "PENDING", "RUNNING"
        second[1].lease_token = "own-running-cascade"
        database.session.commit()
        self.request_deletion(self.base_job)
        for entry in (first, second):
            self.assertEqual(entry[1].status, "CANCELLED")
            self.assertEqual(entry[1].wait_reason, "DELETE_REQUESTED")
            self.assertIsNone(entry[1].lease_token)
        delete_generation_job(self.base_job.id)
        self.assertFalse(self.initial.exists())
        with self.repository.locked() as repository:
            self.assertEqual(repository.command("rev-parse", "HEAD"), self.generation_start)

    def test_cascade_can_resume_when_newest_child_is_deleted_before_parent_failure(self):
        first, second = self.chain()
        root_job, first_id, second_id = self.base_job.id, first[0].id, second[0].id
        self.request_deletion(self.base_job)
        from app.job_deletion import delete_generation_records

        def fail_parent(build, *arguments):
            if build.id == first_id:
                raise OSError("Interrupted parent deletion")
            return delete_generation_records(build, *arguments)

        with patch("app.job_deletion.delete_generation_records", side_effect=fail_parent):
            delete_requested_jobs()
        self.assertIsNone(database.session.get(WebsiteBuild, second_id))
        self.assertIsNotNone(database.session.get(WebsiteBuild, first_id))
        self.assertEqual(database.session.get(Job, root_job).wait_reason, "DELETE_FAILED")
        self.request_deletion(database.session.get(Job, root_job))
        delete_generation_job(root_job)
        self.assertIsNone(database.session.get(WebsiteBuild, first_id))
        self.assertFalse(self.initial.exists())

    def test_new_following_job_not_part_of_the_request_prevents_worker_mutation(self):
        self.request_deletion(self.base_job)
        build, job, directory, _ = self.change()
        with self.assertRaisesRegex(ValueError, "Auftragsfolge"):
            delete_generation_job(self.base_job.id)
        self.assertIsNone(job.wait_reason)
        self.assertTrue(directory.exists())
        self.assertIsNotNone(database.session.get(WebsiteBuild, build.id))
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"changed website")
