import hashlib
from datetime import UTC, datetime

from app.build_progress import BuildProgress
from app.database import database
from app.models import Job, PortalRequest, UpdateRequest, WebsiteBuild
from app.portal_updates import portal_digest
from app.preview_publish import publish_checked_preview
from app.preview_release import prepare_checked_release
from app.preview_requirements import manual_checks, required_build_checks
from integration.preview_release_fixtures import PreviewReleaseCase


class UpdateRollbackCase(PreviewReleaseCase):
    def setUp(self):
        super().setUp()
        prompt, key = "mach die website unscrollable", "d" * 32
        update = UpdateRequest(
            customer_id=self.customer.id,
            message_id="portal:" + hashlib.sha256((self.customer.id + "\0" + key).encode()).hexdigest(),
            content=prompt,
            status="PUSHED",
        )
        database.session.add(update)
        database.session.flush()
        self.portal = PortalRequest(
            customer_id=self.customer.id,
            update_request_id=update.id,
            request_key=key,
            prompt=prompt,
            content_sha256=portal_digest(prompt, []),
        )
        database.session.add(self.portal)
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        build.update_request_id, build.review = update.id, None
        job = database.session.get(Job, self.job_id)
        job.kind, job.payload = "UPDATE", {"update_request_id": update.id}
        self.envelope.update(kind=job.kind, payload=dict(job.payload))
        database.session.add(
            WebsiteBuild(
                id=build.id - 1,
                customer_id=self.customer.id,
                status="PUSHED",
                commit_sha="a" * 40,
                review={"manual_approval": {"approved_at": datetime.now(UTC).isoformat(), "checks": dict.fromkeys(manual_checks, True)}},
            )
        )
        database.session.commit()
        self.progress = BuildProgress(self.payload)
        self.path = "all_websites/" + self.customer.slug + "/index.html"
        self.base = self.source.git(self.seed, "rev-parse", "HEAD")
        self.before = (self.seed / self.path).read_bytes()
        with self.repository(changed=False) as repository:
            (repository.site / "index.html").write_text('<html style="height:100%;overflow:clip">Own clipped content</html>')
            self.progress.save("VALIDATED", base_sha=self.base, checks=dict.fromkeys(required_build_checks(build), "PASSED"), source_tree=None)
            self.rejected = self.publish(repository, validate=lambda commit: prepare_checked_release(self.progress, repository, commit))
            publish_checked_preview(self.progress, repository, self.rejected)
            self.progress.complete(self.rejected, repository.git("rev-parse", self.rejected + ":all_websites/" + repository.slug))
        self.application.config.update(WEBSITE_RUNNER_DIRECTORY=str(self.directory / "own-runner"), WEBSITE_REPOSITORY_URL=str(self.source.remote))
        self.failure = {"task_id": "b" * 32, "version": f"{build.id}:{self.rejected}:1", "error": "TEXT_CLIPPED"}
        self.preview = self.storage / self.customer.slug / "current/index.html"

    def login_portal(self):
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post("/portal/login", data={"customer_code": self.customer.access_code, "csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        with self.client.session_transaction() as session:
            return session["portal_csrf"]
