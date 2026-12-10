import hashlib
from unittest.mock import patch

from app.build_artifact_files import artifact_manifest
from app.build_artifact_records import artifact_records
from app.database import database
from app.models import WebsiteBuild
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_function_inventory import inventory_digest
from app.source_resource_reuse import reuse_static_original_resources
from app.source_resource_storage import store_original_resource, store_original_resource_batch
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class SourceResourceBatchReuseCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()

    def entry(self, url, data):
        identity = {"url": url, "final_url": url, "sha256": hashlib.sha256(data).hexdigest()}
        return {**identity, "key": inventory_digest(identity), "bytes": len(data), "content_type": "image/png"}

    def test_received_resource_batch_commits_one_manifest_and_preserves_every_original_byte(self):
        archive = self.directory / "received"
        archive.mkdir(mode=0o700)
        contents = {f"https://own.example.invalid/image-{index}.png": f"own image {index}".encode() for index in range(16)}
        expected = {url: self.entry(url, data) for url, data in contents.items()}
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            for url, data in contents.items():
                capture_source_response(url, url, "image/png", data)
        with patch("app.build_artifact_records.artifact_manifest", wraps=artifact_manifest) as manifest:
            store_original_resource_batch(self.build.id, "a" * 64, archive, expected)
        self.assertEqual(sum(call.kwargs.get("write", False) for call in manifest.call_args_list), 1)
        rows = artifact_records("resources", self.build.id, source_sha256="a" * 64)
        self.assertEqual({row.url: row.content for row in rows}, contents)

    def test_shared_static_file_reuses_immutable_bytes_but_dynamic_documents_and_conflicts_do_not(self):
        image, dynamic, document = ("https://own.example.invalid/" + name for name in ("image.png", "captcha.asp", "document.png"))
        for url in (image, dynamic, document):
            store_original_resource(self.build.id, "a" * 64, self.entry(url, b"original"), b"original")
        index = [
            {"url": image, "references": {"0": {"media": [0]}}},
            {"url": dynamic, "references": {"0": {"media": [1]}}},
            {"url": document, "references": {"0": {"document": [0]}}},
        ]
        reuse_static_original_resources(self.build.id, "b" * 64, index)
        rows = artifact_records("resources", self.build.id, source_sha256="b" * 64)
        self.assertEqual([row.url for row in rows], [image])
        self.assertEqual(rows[0].content, b"original")
        original = artifact_records("resources", self.build.id, source_sha256="a" * 64, url={image})[0]
        self.assertEqual(rows[0]._files, original._files)
        store_original_resource(self.build.id, "c" * 64, self.entry(image, b"changed"), b"changed")
        reuse_static_original_resources(self.build.id, "d" * 64, index)
        self.assertEqual(artifact_records("resources", self.build.id, source_sha256="d" * 64), [])
