import hashlib
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from sqlalchemy import inspect, select

from app.agent_workspace import AgentWorkspace
from app.build_artifact_records import artifact_records, save_artifact_record
from app.database import database
from app.models import WebsiteAsset, WebsiteBuild
from app.source_archived_media import archived_source_images
from app.source_function_inventory import inventory_digest
from app.source_image_collection import cached_source_images
from app.source_media_preparation import prepare_source_media
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class SourceMediaStreamingCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.build = database.session.scalar(select(WebsiteBuild))
        self.urls = [f"https://own.invalid/image-{index}.png" for index in range(6)]
        page = source_page("".join(f'<img src="{url}">' for url in self.urls), "https://own.invalid/")
        self.state = {"source": {"source_url": page["url"], "pages": [page]}, "media_plan": []}
        self.progress = SimpleNamespace(state=self.state, build_id=self.build.id, verify=lambda **values: None)
        self.progress.save = lambda stage, **values: self.state.update(stage=stage, **values)
        self.workspace = AgentWorkspace(self.directory / "workspace", self.customer.slug)
        self.digests = {}
        for index, url in enumerate(self.urls):
            output = BytesIO()
            Image.new("RGB", (40, 30), (index, 20, 50)).save(output, format="PNG")
            content = output.getvalue() + b"\0" * (9 * 1024 * 1024)
            digest = hashlib.sha256(content).hexdigest()
            self.digests[url] = digest
            save_artifact_record(
                "resources",
                self.build.id,
                source_sha256=inventory_digest(self.state["source"]),
                resource_key=str(index),
                url=url,
                final_url=url,
                content_type="image/png",
                content=content,
                sha256=digest,
                size=len(content),
            )

    def test_more_than_50_mib_is_cached_prepared_and_restored_one_file_at_a_time(self):
        with patch.object(self.workspace, "receive_media", wraps=self.workspace.receive_media) as receive:
            prepare_source_media(self.progress, self.workspace)
            self.assertEqual(len(receive.call_args_list), 6)
            self.assertTrue(all(len(call.args[0]) == 1 for call in receive.call_args_list))
        self.assertEqual(len(self.state["media_library"]), 6)
        self.assertEqual(self.state["source_media_library_policy"], 12)
        assets = database.session.scalars(select(WebsiteAsset)).all()
        for asset in assets:
            database.session.expire(asset, ["content"])
        checked = cached_source_images(self.progress)
        self.assertEqual(len(checked), 6)
        self.assertTrue(all("content" in inspect(asset).unloaded for asset in checked))
        fresh = AgentWorkspace(self.directory / "fresh", self.customer.slug)
        with patch.object(fresh, "receive_media", wraps=fresh.receive_media) as receive:
            prepare_source_media(self.progress, fresh)
            self.assertTrue(all(len(call.args[0]) == 1 for call in receive.call_args_list))
        total = 0
        for entry in self.state["media_library"]:
            content = (fresh.site / entry["path"]).read_bytes()
            total += len(content)
            self.assertEqual(hashlib.sha256(content).hexdigest(), self.digests[entry["url"]])
        self.assertGreater(total, 50 * 1024 * 1024)
        self.assertTrue(all("content" in inspect(asset).unloaded for asset in checked))

    def test_archive_decodes_on_access_and_releases_loaded_original_bytes(self):
        rows = artifact_records("resources", self.build.id)
        from app.media_formats import verified_media

        with (
            patch("app.source_archived_media.artifact_records", return_value=rows),
            patch("app.source_archived_media.verified_media", wraps=verified_media) as verify,
        ):
            archive = archived_source_images(self.progress, self.urls, lazy=True)
            verify.assert_not_called()
            metadata, content = archive[self.urls[0]]
            self.assertEqual(metadata["sha256"], hashlib.sha256(content).hexdigest())
            self.assertEqual(verify.call_count, 1)
            self.assertTrue(all("content" not in vars(row) for row in rows))

    def test_corrupt_cached_image_is_replaced_only_from_the_unchanged_archive(self):
        assets = cached_source_images(self.progress)
        assets[0].content = b"corrupt cached bytes"
        database.session.commit()
        repaired = cached_source_images(self.progress)
        self.assertEqual(len(repaired), 6)
        for asset in repaired:
            self.assertEqual(asset.sha256, self.digests[asset.source_url])
            self.assertIn("content", inspect(asset).unloaded)

    def test_workspace_excludes_image_totals_but_preserves_other_file_budgets(self):
        from app.agent_files import AgentFileError

        with patch("app.agent_workspace.maximum_website_bytes", 32):
            self.workspace.receive_media({"assets/one.png": b"x" * 100, "assets/two.jpg": b"y" * 100})
            self.workspace.apply({"files": [{"path": "index.html", "content": "Own"}], "delete": []})
            self.assertEqual(len(self.workspace.inventory()), 3)
            with self.assertRaises(AgentFileError):
                self.workspace.receive_media({"assets/document.pdf": b"z" * 33})
        fresh = AgentWorkspace(self.directory / "limited", self.customer.slug)
        with patch("app.agent_workspace.maximum_website_file_bytes", 32), self.assertRaises(AgentFileError):
            fresh.receive_media({"assets/one.png": b"x" * 33})

    def test_image_assets_do_not_consume_download_budget(self):
        from app.media_process import MediaUnavailable
        from app.website_media_budget import require_asset_budget

        cached_source_images(self.progress)
        with patch("app.website_media_budget.maximum_website_bytes", 32):
            require_asset_budget(self.build.id, "assets/new.png", b"x" * 100)
            require_asset_budget(self.build.id, "assets/document.pdf", b"x" * 32)
            with self.assertRaises(MediaUnavailable):
                require_asset_budget(self.build.id, "assets/document.pdf", b"x" * 33)
