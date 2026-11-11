import hashlib
from io import BytesIO
from unittest.mock import patch

from flask import g
from PIL import Image

from app.agent_workspace import AgentWorkspace
from app.build_progress import BuildProgress
from app.database import database
from app.media_formats import verified_media
from app.models import WebsiteAsset, WebsiteBuild
from app.queue import claim, enqueue
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


def own_image(color=(1, 2, 3), format="PNG"):
    output = BytesIO()
    Image.new("RGB", (1, 1), color).save(output, format=format)
    return output.getvalue()


class MediaCacheCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.build.status, self.build.review, self.build.commit_sha = "PENDING", None, None
        database.session.commit()
        self.payload = {"build_id": self.build.id}
        self.job_id = enqueue("BUILD", "own-media-cache", self.payload)
        database.session.commit()
        g.job_envelope = self.envelope = claim()
        self.addCleanup(g.pop, "job_envelope", None)
        self.progress = BuildProgress(self.payload)
        self.workspace = AgentWorkspace(self.directory / "workspace", self.customer.slug)
        self.response = {"files": [{"path": "index.html", "content": "Own index"}], "delete": []}
        self.workspace.apply(self.response)
        self.content, self.remote_type = own_image(), "image/png"
        self.remote_content, self.source_hash_override = self.content, None
        self.url = "https://own.example.invalid/own.png"
        self.plan = [{"path": "media/own.png", "url": self.url}]
        self.configure(self.plan)
        boundary = patch("app.media_cache.collect_public_media", side_effect=self.collect)
        self.transport = boundary.start()
        self.addCleanup(boundary.stop)

    def configure(self, plan, base_names=None):
        self.progress.save(
            "GENERATED",
            response=self.response,
            source={"pages": [{"media": [{"url": entry["url"]} for entry in plan]}]},
            media_plan=plan,
            base_names=base_names or ["index.html"],
        )

    def collect(self, url):
        extension, mime, content = verified_media(self.remote_type, self.remote_content)
        return {
            "extension": extension,
            "content_type": mime,
            "source_sha256": self.source_hash_override or hashlib.sha256(self.remote_content).hexdigest(),
            "sha256": hashlib.sha256(content).hexdigest(),
            "final_url": url,
        }, content

    def cache(self, path="media/own.png", url=None, content=None, build_id=None):
        content = self.content if content is None else content
        digest = hashlib.sha256(content).hexdigest()
        row = WebsiteAsset(
            build_id=build_id or self.build.id,
            path=path,
            source_url=url or self.url,
            content_type="image/png",
            source_sha256=digest,
            sha256=digest,
            content=content,
        )
        database.session.add(row)
        database.session.commit()
        return row

    def fresh_workspace(self):
        self.fresh_count = getattr(self, "fresh_count", 0) + 1
        workspace = AgentWorkspace(self.directory / f"fresh-workspace-{self.fresh_count}", self.customer.slug)
        workspace.apply(self.response)
        return workspace
