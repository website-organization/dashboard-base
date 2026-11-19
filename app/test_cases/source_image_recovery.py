from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.media_process import MediaHttpUnavailable, MediaUnavailable
from app.source_image_recovery import collect_source_image, declared_image_recoveries


class SourceImageRecoveryCases(TestCase):
    def source(self):
        element = {"tag": "img", "attributes": {"src": "4_", "data-nxs-id": "3190", "data-nxs-s": "4"}, "parent": None, "text": ""}
        self.url = "https://own.example.invalid/nextshopcms/4_"
        return {"pages": [{"media": [{"url": self.url, "kind": "img"}], "interactive_elements": [element]}]}

    def test_image_recovery_requires_exact_original_cms_asset_declaration_without_mutating_source(self):
        source = self.source()
        original = deepcopy(source)
        recovery = declared_image_recoveries(source)[self.url]
        self.assertEqual(recovery["url"], "https://own.example.invalid/nextshopcms/cmsimage.asp?id=3190&fkt=4")
        self.assertEqual((recovery["asset_id"], recovery["variant"]), ("3190", "4"))
        self.assertEqual(source, original)
        for changed in [{"src": "other"}, {"data-nxs-id": "3190&host=other"}, {"data-nxs-s": "3"}]:
            candidate = deepcopy(source)
            candidate["pages"][0]["interactive_elements"][0]["attributes"].update(changed)
            self.assertEqual(declared_image_recoveries(candidate), {})
        for suffix in ["?token=value", "#part"]:
            candidate = deepcopy(source)
            candidate["pages"][0]["media"][0]["url"] += suffix
            self.assertEqual(declared_image_recoveries(candidate), {})
        other = deepcopy(source["pages"][0]["interactive_elements"][0])
        other["attributes"]["data-nxs-id"] = "3191"
        source["pages"][0]["interactive_elements"].append(other)
        with self.assertRaises(MediaUnavailable):
            declared_image_recoveries(source)

    def test_image_recovery_preserves_original_http_failure_and_binds_actual_verified_image(self):
        recovery = declared_image_recoveries(self.source())[self.url]
        metadata = {"final_url": recovery["url"], "content_type": "image/png", "sha256": "a" * 64}
        for status in [404, 410]:
            with patch("app.source_image_recovery.collect_public_media", side_effect=[MediaHttpUnavailable(status), (metadata, b"own")]) as fetch:
                url, (result, content) = collect_source_image((self.url, False, recovery))
            self.assertEqual((url, content), (self.url, b"own"))
            self.assertEqual([call.args[0] for call in fetch.call_args_list], [self.url, recovery["url"]])
            self.assertEqual(result["source_recovery"]["original_status"], status)
            self.assertEqual((result["source_recovery"]["sha256"], result["source_recovery"]["bytes"]), ("a" * 64, 3))
        with patch("app.source_image_recovery.collect_public_media", return_value=(metadata, b"own")) as fetch:
            self.assertEqual(collect_source_image((self.url, False, recovery)), (self.url, (metadata, b"own")))
            fetch.assert_called_once_with(self.url)

    def test_image_recovery_rejects_transient_failures_unverified_replacements_and_missing_assets(self):
        recovery = declared_image_recoveries(self.source())[self.url]
        for failure in [MediaHttpUnavailable(403), MediaHttpUnavailable(429), MediaHttpUnavailable(500), MediaUnavailable("Unverified")]:
            with patch("app.source_image_recovery.collect_public_media", side_effect=failure) as fetch, self.assertRaises(MediaUnavailable):
                collect_source_image((self.url, False, recovery))
            fetch.assert_called_once_with(self.url)
        for metadata in [
            {"final_url": recovery["url"], "content_type": "text/html"},
            {"final_url": recovery["url"] + "&other=1", "content_type": "image/png"},
        ]:
            with (
                patch("app.source_image_recovery.collect_public_media", side_effect=[MediaHttpUnavailable(404), (metadata, b"own")]),
                self.assertRaises(MediaUnavailable),
            ):
                collect_source_image((self.url, False, recovery))
