from unittest import TestCase

from app.agent_files import AgentFileError
from app.agent_media import source_media_plan
from app.source_cms_variants import cms_quality_candidate, cms_variant_family
from app.source_image_variant_candidates import named_image_groups
from app.test_cases.named_image_variants import variant_asset


class SourceQualityRecoveryCases(TestCase):
    def setUp(self):
        self.url = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=7&size=2"
        self.candidate_url = cms_quality_candidate(self.url)

    def test_candidate_family_never_combines_foreign_assets_or_ambiguous_parameter_sets(self):
        self.assertEqual(cms_variant_family(self.url), cms_variant_family(self.candidate_url))
        assets = [variant_asset(self.url, (160, 80)), variant_asset(self.candidate_url, (320, 160))]
        self.assertEqual(named_image_groups(assets), [])
        self.assertEqual(named_image_groups(assets, [self.candidate_url]), [assets])
        source = {"pages": [{"media": [{"url": self.url}], "links": []}]}
        plan = [{"path": "assets/own.png", "url": self.candidate_url}]
        self.assertEqual(source_media_plan(plan, source, {"files": [], "delete": []}), plan)
        with self.assertRaises(AgentFileError):
            source_media_plan([{**plan[0], "url": self.candidate_url.replace("id=7", "id=8")}], source, {"files": [], "delete": []})
        for address in [self.url + "&id=8", self.url + "&token=private", self.url + "#other", "file:///cmsimage.asp?id=7"]:
            self.assertIsNone(cms_quality_candidate(address))
        self.assertNotEqual(cms_variant_family(self.url), cms_variant_family(self.url.replace("id=7", "id=8")))
        self.assertNotEqual(cms_variant_family(self.url), cms_variant_family(self.url.replace("own.example", "other.example")))
