import hashlib
import os
from html import escape
from unittest.mock import patch

from app.job_deferred import JobDeferred
from app.original_catalogue_storage import prepare_original_catalogue
from app.source_audit_execution import prepare_original_audit
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_function_inventory import inventory_digest
from app.source_resource_inventory import original_resource_index
from app.source_resource_preparation import captured_original_resources
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase
from integration.source_audit_fixture import original_audit_proof, publish_original_audit_proof


class OriginalDisplayCase(MediaCacheCase):
    def setUp(self):
        super().setUp()
        self.content = self.remote_content = own_quality_image((160, 80))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.url = getattr(self, "original_image_address", self.url)
        self.document_url = "https://own.example.invalid/"
        html = (
            '<html lang="de"><title>Original</title><p>Originalinhalt</p><img src="'
            + escape(self.url, quote=True)
            + '" width="60" height="30"></html>'
        ).encode()
        page = {**source_page(html.decode(), self.document_url), "aliases": [], "document_sha256": hashlib.sha256(html).hexdigest()}
        source = {"source_url": self.document_url, "pages": [page]}
        archive = self.directory / "original-display-archive"
        archive.mkdir(mode=0o700)
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            for url, mime, content in [(self.document_url, "text/html", html), (self.url, "image/png", self.content)]:
                capture_source_response(url, url, mime, content)
        snapshot = store_source_snapshot(self.build.id, source, archive)
        self.progress.state.pop("response")
        self.progress.save(
            "SOURCE_FILES_READY",
            source=source,
            original_snapshot=snapshot,
            media_plan=[],
            original_resources={
                "source_sha256": inventory_digest(source),
                "coverage_complete": True,
                "index": original_resource_index(source),
                "responses": captured_original_resources(self.build.id, inventory_digest(source), [self.document_url, self.url]),
            },
        )
        requests, responses = self.directory / "requests", self.directory / "responses"
        for directory in [requests, responses]:
            directory.mkdir(mode=0o770)
        self.application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        proof = original_audit_proof(self.progress, responses)
        for view in proof["views"]:
            view["document"]["media"] = [{"url": self.url, "alt": "", "width": 60, "height": 30, "natural_width": 160, "natural_height": 80}]
        publish_original_audit_proof(self.progress, responses, proof)
        prepare_original_audit(self.progress)
        self.catalogue = prepare_original_catalogue(self.progress)
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
