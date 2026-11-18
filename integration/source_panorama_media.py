from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.database import database
from app.media_cache import media_assets
from app.media_process import MediaUnavailable
from app.models import WebsiteAsset
from app.source_panorama_media import prepare_panorama_media
from integration.media_cache_fixtures import MediaCacheCase


class ActualPanoramaMediaCases(MediaCacheCase):
    def prepare(self):
        output = BytesIO()
        Image.new("RGB", (100, 100), (20, 90, 160)).save(output, format="PNG")
        self.remote_content = output.getvalue()
        self.faces = [f"https://own.example.invalid/face-{index}.png" for index in range(6)]
        source = {
            "pages": [
                {
                    "media": [{"url": url, "kind": "panorama-face"} for url in self.faces],
                    "panoramas": [
                        {
                            "scenes": [
                                {"faces": self.faces, "tile_scale": 1.25, "face_size": 100, "unsupported_nodes": []},
                            ]
                        }
                    ],
                }
            ]
        }
        self.progress.save("GENERATING", source=source, media_plan=[])
        boundary = patch("app.source_panorama_media.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)

    def test_original_panorama_projection_cache_resume_and_download_alias_share_the_exact_verified_pixels(self):
        self.prepare()
        prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.progress.state["stage"], "GENERATING")
        self.assertEqual(len(self.progress.state["media_plan"]), 6)
        self.assertEqual(self.transport.call_count, 6)
        self.assertEqual(database.session.query(WebsiteAsset).count(), 6)
        expected = self.workspace.files()
        for entry in self.progress.state["media_library"]:
            self.assertEqual((entry["quality"], entry["width"], entry["height"]), ("ORIGINAL_PROJECTION", 80, 80))
            self.assertTrue(entry["path"].endswith(".webp"))
        fresh = self.fresh_workspace()
        prepare_panorama_media(self.progress, fresh)
        self.assertEqual(fresh.files(), expected)
        self.assertEqual(self.transport.call_count, 6)
        self.assertEqual(len(self.progress.state["media_plan"]), 6)
        alias = {"path": "media/alias.webp", "url": self.faces[0]}
        self.progress.save("GENERATED", media_plan=[*self.progress.state["media_plan"], alias])
        self.assertEqual(media_assets(self.progress, fresh)["media"], "PASSED")
        first = next(entry for entry in self.progress.state["media_library"] if entry["url"] == self.faces[0])
        self.assertEqual(fresh.files()[alias["path"]], expected[first["path"]])
        self.assertEqual(self.transport.call_count, 7)

    def test_changed_original_cannot_replace_a_missing_cached_projection_on_resume(self):
        self.prepare()
        prepare_panorama_media(self.progress, self.workspace)
        original = self.workspace.files()
        asset = database.session.query(WebsiteAsset).order_by(WebsiteAsset.path).first()
        asset.content = None
        database.session.commit()
        output = BytesIO()
        Image.new("RGB", (100, 100), "red").save(output, format="PNG")
        self.remote_content = output.getvalue()
        with self.assertRaises(MediaUnavailable):
            prepare_panorama_media(self.progress, self.workspace)
        self.assertEqual(self.workspace.files(), original)
        self.assertEqual(self.progress.state["stage"], "GENERATING")
