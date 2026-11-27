from copy import deepcopy
from unittest import TestCase

from app.media_process import MediaUnavailable
from app.source_image_recovery import declared_image_recoveries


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
