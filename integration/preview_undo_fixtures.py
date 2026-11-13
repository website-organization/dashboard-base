import hashlib
import json
from datetime import UTC, datetime

from flask import g
from sqlalchemy import text, update

from app.build_progress import BuildProgress
from app.database import database
from app.models import Domain, Job, PortalRequest, UpdateRequest, WebsiteBuild, WebsiteHealth
from app.portal_updates import portal_digest
from app.preview_address import preview_url
from app.preview_publish import publish_checked_preview
from app.preview_release import prepare_checked_release
from app.preview_requirements import manual_checks, required_build_checks
from app.website_publication import published_website
from integration.preview_release_fixtures import PreviewReleaseCase


class DemoUndoCase(PreviewReleaseCase):
    def setUp(self):
        super().setUp()
        self.path = "all_websites/" + self.customer.slug + "/index.html"
        self.before = b'<!doctype html><html><head><meta name="viewport" content="width=device-width"></head><body>Before</body></html>'
        (self.seed / self.path).write_bytes(self.before)
        self.base = self.commit_seed("Own previous validated demo")
        self.base_tree = self.source.git(self.seed, "rev-parse", self.base + ":all_websites/" + self.customer.slug)
        prompt, key = "Change the heading", "e" * 32
        request = UpdateRequest(
            customer_id=self.customer.id,
            message_id="portal:" + hashlib.sha256((self.customer.id + "\0" + key).encode()).hexdigest(),
            content=prompt,
            status="PUSHED",
        )
        database.session.add(request)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=self.customer.id,
                update_request_id=request.id,
                request_key=key,
                prompt=prompt,
                content_sha256=portal_digest(prompt, []),
            )
        )
        original = database.session.get(WebsiteBuild, self.progress.build_id)
        original.update_request_id, original.review = request.id, None
        previous = WebsiteBuild(id=original.id - 1, customer_id=self.customer.id, status="PUSHED", commit_sha=self.base)
        database.session.add(previous)
        database.session.flush()
        previous.review = {
            "source_tree": self.base_tree,
            "checks": dict.fromkeys(required_build_checks(previous), "PASSED"),
            "manual_approval": {"approved_at": datetime.now(UTC).isoformat(), "checks": dict.fromkeys(manual_checks, True)},
        }
        self.previous_id = previous.id
        job = database.session.get(Job, self.job_id)
        job.kind, job.payload = "UPDATE", {"update_request_id": request.id}
        database.session.commit()
        self.progress = BuildProgress(self.payload)
        with self.repository(changed=False) as repository:
            (repository.site / "index.html").write_bytes(self.before.replace(b"Before", b"After"))
            self.progress.save("VALIDATED", base_sha=self.base, checks=dict.fromkeys(required_build_checks(original), "PASSED"))
            self.changed = self.publish(repository, validate=lambda commit: prepare_checked_release(self.progress, repository, commit))
            publish_checked_preview(self.progress, repository, self.changed)
            self.progress.complete(self.changed, repository.git("rev-parse", self.changed + ":all_websites/" + repository.slug))
        self.application.config.update(WEBSITE_RUNNER_DIRECTORY=str(self.directory / "own-runner"), WEBSITE_REPOSITORY_URL=str(self.source.remote))
        database.session.execute(update(Job).values(status="DONE"))
        database.session.execute(text("SELECT setval(pg_get_serial_sequence('website_builds', 'id'), :identifier)"), {"identifier": original.id})
        g.pop("job_envelope", None)
        publication = published_website(self.customer.slug)
        database.session.add(
            WebsiteHealth(
                slug=self.customer.slug,
                mode="preview",
                commit_sha=publication["commit"],
                release_sequence=publication["sequence"],
                url=preview_url(self.customer.slug),
                status="PASSED",
                checked_at=datetime.now(UTC),
                result={"failures": []},
            )
        )
        self.live = {"commit": self.base, "sequence": 1, "source_tree": self.base_tree, "slug": self.customer.slug, "version": 1}
        production = self.directory / "own-production-storage"
        self.application.config["WEBSITE_PRODUCTION_STORAGE_DIRECTORY"] = str(production)
        release = production / self.customer.slug / "releases" / ("000000000001-" + self.base)
        release.mkdir(parents=True)
        self.live_entry = release / "index.html"
        self.live_entry.write_bytes(self.before)
        (release / ".website-release.json").write_text(json.dumps(self.live))
        (production / self.customer.slug / "current").symlink_to("releases/" + release.name)
        database.session.add(Domain(customer_id=self.customer.id, hostname="own-live.example", active_publication=self.live))
        database.session.commit()
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post("/portal/login", data={"customer_code": self.customer.access_code, "csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        state = self.client.get("/portal/state")
        self.assertEqual(state.status_code, 200, state.json)
        self.assertIsNotNone(state.json["undo_token"], state.json)
        self.token, self.csrf = state.json["undo_token"], state.json["csrf_token"]

    def undo(self, token=None, confirmed="true", csrf=None):
        return self.client.post(
            "/portal/undo",
            data={
                "confirmation_token": self.token if token is None else token,
                "confirmed": confirmed,
                "csrf_token": self.csrf if csrf is None else csrf,
            },
        )
