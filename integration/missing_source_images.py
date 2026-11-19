from unittest.mock import patch

from app.media_missing_image import missing_image_body, missing_image_response
from app.media_process import MediaImageUnavailable
from app.source_document import SourceDocument
from app.source_generation_hints import generation_text_hints
from app.source_media_preparation import prepare_source_media
from app.source_media_scope import source_media_scope
from integration.media_cache_fixtures import MediaCacheCase


class ActualMissingImageCases(MediaCacheCase):
    def prepare(self, alt="", linked=False):
        self.absent = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=123&fkt=2"
        image = f'<img src="{self.absent}" alt="{alt}" data-nxs-id="123" data-nxs-s="2">'
        parser = SourceDocument(self.url)
        parser.feed("<main>Original information" + ("<a href='/original'>" + image + "</a>" if linked else image) + f'<img src="{self.url}"></main>')
        parser.close()
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [parser.document()]}, media_plan=[])

    def missing_transport(self, url):
        if url == self.absent:
            raise MediaImageUnavailable(missing_image_response(url, "text/html", missing_image_body))
        return self.collect(url)

    def test_actual_preparation_records_empty_original_failure_and_restores_available_images_without_false_image_success(self):
        self.prepare()
        with patch("app.source_image_recovery.collect_public_media", side_effect=self.missing_transport) as fetch:
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(len(self.progress.state["media_library"]), 1)
        self.assertNotEqual(self.progress.state["media_library"][0]["url"], self.absent)
        self.assertIn(self.absent, self.progress.state["source_image_unavailable"])
        page = self.progress.state["source"]["pages"][0]
        self.assertEqual(len(source_media_scope(self.progress.state, page)), 1)
        self.assertEqual(len(generation_text_hints(self.progress.state, page, 0)["unavailable_media"]), 1)
        with patch("app.source_image_recovery.collect_public_media") as fetch:
            prepare_source_media(self.progress, self.fresh_workspace())
            fetch.assert_not_called()

    def test_original_image_label_or_click_function_still_blocks_on_missing_source(self):
        self.prepare(alt="Original information")
        with patch("app.source_image_recovery.collect_public_media", side_effect=self.missing_transport), self.assertRaises(MediaImageUnavailable):
            prepare_source_media(self.progress, self.workspace)
        self.assertNotIn("source_image_unavailable", self.progress.state)
        self.assertNotIn("source_media_version", self.progress.state)
