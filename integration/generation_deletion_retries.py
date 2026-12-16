from app.database import database
from app.job_deletion import delete_generation_job
from app.models import WebsiteBuild
from integration.generation_deletion_fixtures import GenerationDeletionCase


class GenerationDeletionRetryCases(GenerationDeletionCase):
    def test_discarded_attempt_in_older_build_does_not_block_latest_deletion(self):
        with self.repository.locked() as repository:
            discarded = repository.snapshot("Discarded generation attempt")
            repository.point(f"refs/website-builds/{self.base.id}/after/1-4-0", discarded)
            repository.restore(self.generation_end)
        build, job, directory, _ = self.change()
        identifier = build.id
        self.request_deletion(job)
        delete_generation_job(job.id)
        self.assertIsNone(database.session.get(WebsiteBuild, identifier))
        self.assertFalse(directory.exists())
        self.assertEqual((self.site / "page.tsx").read_bytes(), b"changed website")
        with self.repository.locked() as repository:
            self.assertNotEqual(repository.command("rev-parse", "HEAD"), self.generation_start)
            self.assertEqual(repository.reference(f"refs/website-builds/{self.base.id}/after/1-4-0"), discarded)
