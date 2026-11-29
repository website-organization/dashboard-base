import hashlib
from copy import deepcopy
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.build_artifact_records import artifact_records, persist_artifact_record
from app.database import database
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.panorama_projection import project_original_face
from app.source_function_inventory import inventory_digest
from app.source_panorama_media import prepare_panorama_media
from app.source_resource_storage import store_original_resource
from integration.media_cache_fixtures import MediaCacheCase
from integration.source_panorama_media import ActualPanoramaMediaCases


class ArchivedPanoramaMediaCases(MediaCacheCase):
    prepare = ActualPanoramaMediaCases.prepare

    def archive(self):
        for url in self.faces:
            digest = hashlib.sha256(self.remote_content).hexdigest()
            identity = {"url": url, "final_url": url, "sha256": digest}
            entry = {**identity, "key": inventory_digest(identity), "bytes": len(self.remote_content), "content_type": "application/octet-stream"}
            store_original_resource(self.build.id, inventory_digest(self.progress.state["source"]), entry, self.remote_content)
        database.session.commit()

    def old_projection(self):
        content = self.remote_content
        path = "assets/panorama-" + "0" * 20 + ".webp"
        row = self.cache(path=path, url=self.faces[0], content=content)
        self.workspace.receive_media({path: content})
        entry = {
            "path": path,
            "url": self.faces[0],
            "width": 100,
            "height": 100,
            "quality": "ORIGINAL_PROJECTION",
            "sha256": row.sha256,
            "source_sha256": row.source_sha256,
        }
        self.progress.save("GENERATING", media_plan=[{"path": path, "url": self.faces[0]}], media_library=[entry])
        return row

    def test_secured_original_bytes_are_projected_and_resumed_without_new_http_requests_even_when_a_projection_is_missing(self):
        self.prepare()
        self.archive()
        prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.transport.call_count, 0)
        expected = self.workspace.files()
        asset = database.session.query(WebsiteAsset).first()
        asset.content = None
        database.session.commit()
        prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.workspace.files(), expected)
        fresh = self.fresh_workspace()
        prepare_panorama_media(self.progress, fresh)
        self.assertEqual(fresh.files(), expected)
        self.assertEqual(self.transport.call_count, 0)

    def test_corrupted_or_missing_declared_archived_originals_fail_before_any_network_fallback_or_workspace_change(self):
        self.prepare()
        self.archive()
        row = next(iter(artifact_records("resources", None)), None)
        original = {field: getattr(row, field) for field in ["content", "size", "resource_key", "sha256"]}
        before = self.workspace.files()
        for field, changed in [("content", b"changed"), ("size", row.size + 1), ("resource_key", "f" * 64), ("sha256", "e" * 64)]:
            setattr(row, field, changed)
            database.session.commit()
            with self.subTest(field=field), self.assertRaises(MediaUnavailable):
                prepare_panorama_media(self.progress, self.workspace)
            self.assertEqual(self.workspace.files(), before)
            setattr(row, field, original[field])
            database.session.commit()
        row.content = b"not an image"
        persist_artifact_record(row)
        row.size = len(row.content)
        persist_artifact_record(row)
        row.sha256 = hashlib.sha256(row.content).hexdigest()
        persist_artifact_record(row)
        row.resource_key = inventory_digest({"url": row.url, "final_url": row.final_url, "sha256": row.sha256})
        persist_artifact_record(row)
        database.session.commit()
        with self.assertRaisesRegex(MediaUnavailable, "gültiges unterstütztes Bild"):
            prepare_panorama_media(self.progress, self.workspace)
        for field, value in original.items():
            setattr(row, field, value)
        database.session.commit()
        self.progress.save("GENERATING", original_resources={"responses": {row.url: {"status": "CAPTURED", "sha256": row.sha256}}})
        database.session.delete(row)
        database.session.commit()
        with self.assertRaisesRegex(MediaUnavailable, "Quellarchiv"):
            prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.transport.call_count, 0)

    def test_new_projection_policy_removes_only_verified_obsolete_generated_files_and_keeps_single_current_url_bindings(self):
        self.prepare()
        self.archive()
        old = self.old_projection()
        old_path = old.path
        keep = "assets/panorama-logo.png"
        self.cache(path=keep, url="https://own.example.invalid/kept.png", content=self.remote_content)
        self.workspace.receive_media({keep: self.remote_content})
        ordinary = {"path": keep, "url": "https://own.example.invalid/kept.png", "sha256": hashlib.sha256(self.remote_content).hexdigest()}
        self.progress.save(
            "GENERATING", media_plan=[*self.progress.state["media_plan"], ordinary], media_library=[*self.progress.state["media_library"], ordinary]
        )
        _, projected = project_original_face({}, self.remote_content, {"scale": 1.25, "size": 100})
        with patch("app.source_panorama_media.maximum_website_bytes", 6 * len(projected) + len(self.remote_content)):
            prepare_panorama_media(self.progress, self.workspace)
        self.assertNotIn(old_path, self.workspace.files())
        self.assertEqual(self.workspace.files()[keep], self.remote_content)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 7)
        for field in ["media_plan", "media_library"]:
            entries = self.progress.state[field]
            self.assertEqual(len(entries), 7)
            self.assertEqual(len({entry["url"] for entry in entries}), 7)
        self.assertEqual(self.transport.call_count, 0)

    def test_modified_obsolete_workspace_file_and_conflicting_archived_responses_are_not_silently_overwritten(self):
        self.prepare()
        self.archive()
        old = self.old_projection()
        (self.workspace.site / old.path).write_bytes(b"own changed file")
        before = deepcopy(self.workspace.files())
        with self.assertRaisesRegex(MediaUnavailable, "Workspace verändert"):
            prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.workspace.files(), before)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 1)
        (self.workspace.site / old.path).write_bytes(old.content)
        stream = BytesIO()
        Image.new("RGB", (100, 100), "blue").save(stream, format="PNG")
        content = stream.getvalue()
        identity = {"url": self.faces[0], "final_url": self.faces[0], "sha256": hashlib.sha256(content).hexdigest()}
        store_original_resource(
            self.build.id,
            inventory_digest(self.progress.state["source"]),
            {**identity, "key": inventory_digest(identity), "bytes": len(content), "content_type": "image/png"},
            content,
        )
        database.session.commit()
        with self.assertRaisesRegex(MediaUnavailable, "widersprüchliche"):
            prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.transport.call_count, 0)
