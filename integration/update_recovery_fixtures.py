import hashlib

from app.build_progress import BuildProgress
from app.database import database
from app.models import Job, PortalRequest, UpdateRequest, WebsiteAsset, WebsiteBuild
from app.portal_updates import portal_digest
from integration.build_fixtures import ActualBuildCase
from integration.fixtures import approved_customer


class UpdateRecoveryCase(ActualBuildCase):
    def setUp(self):
        super().setUp()
        key, prompt = "a" * 32, "Own isolated authorized update"
        update = UpdateRequest(
            customer_id=self.customer.id,
            message_id="portal:" + hashlib.sha256((self.customer.id + "\0" + key).encode()).hexdigest(),
            content=prompt,
        )
        database.session.add(update)
        database.session.flush()
        database.session.add(
            PortalRequest(
                customer_id=self.customer.id,
                update_request_id=update.id,
                request_key=key,
                prompt=prompt,
                content_sha256=portal_digest(prompt, []),
            )
        )
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        build.update_request_id, build.review = update.id, None
        job = database.session.get(Job, self.job_id)
        job.kind, job.payload = "UPDATE", {"update_request_id": update.id}
        database.session.commit()
        self.envelope.update(kind="UPDATE", payload=dict(job.payload))
        self.progress = BuildProgress(self.payload)
        foreign = approved_customer(2)
        other = database.session.query(WebsiteBuild).filter_by(customer_id=foreign.id).one()
        self.assets = []
        for identifier in [build.id, other.id]:
            asset = WebsiteAsset(
                build_id=identifier,
                path="own.png",
                source_url="https://own.example.invalid/own.png",
                content_type="image/png",
                source_sha256="a" * 64,
                sha256="b" * 64,
                content=b"Own cached bytes",
            )
            database.session.add(asset)
            self.assets.append(asset)
        database.session.commit()
