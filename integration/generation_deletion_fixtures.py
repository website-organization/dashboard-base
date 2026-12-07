from sqlalchemy import select

from app.admin_change_identity import lead_directory
from app.build_artifact_files import write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.lead_git_repository import LeadGitRepository
from app.models import Job, UpdateRequest, WebsiteBuild
from app.website_pipeline_state import initial_pipeline
from integration.inventory_fixtures import InventoryCase


class GenerationDeletionCase(InventoryCase):
    def setUp(self):
        super().setUp()
        self.owner = self.customer(1, ordered=False)
        self.base = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == self.owner.id))
        self.base.commit_sha, self.base.status = None, "FAILED"
        self.initial = build_artifact_directory(self.base.id)
        self.lead = lead_directory(self.initial)
        self.repository = LeadGitRepository(self.lead)
        write_artifact_file(self.lead / "retained.txt", b"before generation")
        self.base_job = self.job(self.base)
        self.generation_start = self.checkpoint(self.base)
        self.site = self.initial / "website-code"
        self.site.mkdir(mode=0o700)
        write_artifact_file(self.site / "page.tsx", b"original website")
        with self.repository.locked() as repository:
            self.generation_end = repository.snapshot("Generation phase")
            repository.point(f"refs/website-builds/{self.base.id}/after/1-2-0", self.generation_end)

    def job(self, build, admin=False):
        job = Job(
            kind="UPDATE" if admin else "BUILD",
            payload={"update_request_id": build.update_request_id, "admin_change": True} if admin else {"build_id": build.id},
            status="FAILED",
            deduplication_key=f"own-deletion-{build.id}",
        )
        database.session.add(job)
        database.session.commit()
        return job

    def checkpoint(self, build):
        with self.repository.locked() as repository:
            commit = repository.snapshot(f"Before build {build.id}")
            repository.point(f"refs/website-builds/{build.id}/start", commit)
        build.review = {"independent_website": True, "pipeline": initial_pipeline(7 if build.update_request_id else 6), "lead_git": {"start": commit}}
        database.session.commit()
        return commit

    def change(self):
        request = UpdateRequest(customer_id=self.owner.id, message_id="own-admin-deletion", content="Own admin change")
        database.session.add(request)
        database.session.flush()
        build = WebsiteBuild(customer_id=self.owner.id, update_request_id=request.id, status="FAILED")
        database.session.add(build)
        database.session.flush()
        job = self.job(build, admin=True)
        directory = build_artifact_directory(build.id)
        commit = self.checkpoint(build)
        write_artifact_file(self.site / "page.tsx", b"changed website")
        write_artifact_file(directory / "result.txt", b"own change result")
        with self.repository.locked() as repository:
            end = repository.snapshot("Admin change phase")
            repository.point(f"refs/website-builds/{build.id}/after/1-2-0", end)
        return build, job, directory, commit

    def request_deletion(self, job, expected=202):
        response = self.admin_client.delete(f"/api/jobs/{job.id}", headers=self.headers)
        self.assertEqual(response.status_code, expected, response.json)
        return response
