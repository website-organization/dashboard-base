import hashlib
from unittest.mock import patch

from app.agent_errors import CodexUnavailable
from app.agent_files import AgentFileError
from app.agent_media import source_media_plan
from app.build_progress import BuildProgress
from app.database import database
from app.image_comparison import comparison_fields
from app.image_quality_cache import image_quality_policy
from app.models import WebsiteImageQuality
from app.source_cms_variants import cms_quality_candidate, cms_variant_family, recovered_quality_urls
from app.source_image_variant_candidates import named_image_groups
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from app.test_cases.named_image_variants import variant_asset
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase


class SourceQualityRecoveryCases(MediaCacheCase):
    def setUp(self):
        super().setUp()
        self.url = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=7&size=2"
        self.candidate_url = cms_quality_candidate(self.url)
        self.small, self.large = own_quality_image((160, 80)), own_quality_image((320, 160))
        self.small_sha, self.large_sha = [hashlib.sha256(content).hexdigest() for content in [self.small, self.large]]
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}], "links": []}]})
        self.information = {
            "images": {digest: {"kind": "VISUAL_CONTENT", "texts": ["Own logo"], "uncertain": False} for digest in [self.small_sha, self.large_sha]}
        }
        self.comparison = {**dict.fromkeys(comparison_fields, True), "findings": []}
        for target, effect in [
            ("app.source_image_recovery.collect_public_media", self.original),
            ("app.source_quality_candidate.collect_public_media", self.replacement),
            ("app.image_quality_cache.image_quality_call", self.quality),
        ]:
            boundary = patch(target, side_effect=effect)
            handle = boundary.start()
            self.addCleanup(boundary.stop)
            if "source_quality_candidate" in target:
                self.recovery_transport = handle

    def original(self, url):
        self.remote_content = self.small
        return self.collect(url)

    def replacement(self, url):
        self.remote_content = self.large
        return self.collect(url)

    def quality(self, images, prompt, schema):
        digests = schema["properties"]["images"]["required"]
        return {
            "images": {
                digest: {"kind": "ICON", "decision": "NATIVE_SIZE" if digest == self.large_sha else "AUTHENTIC_REQUIRED"} for digest in digests
            }
        }

    def test_first_native_preparation_recovers_a_proven_larger_original_and_keeps_the_negative_and_all_same_byte_aliases(self):
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=self.comparison) as compare,
            patch("app.source_image_variant_evidence.image_quality_call", return_value=self.information) as read,
        ):
            prepare_source_media(self.progress, self.workspace)
            entry = self.progress.state["media_library"][0]
            self.assertEqual(entry["url"], self.candidate_url)
            self.assertEqual(set(entry["source_urls"]), {self.url, self.url.replace("size=2", "size=3")})
            self.assertEqual(self.workspace.files()[entry["path"]], self.large)
            self.assertEqual(recovered_quality_urls(self.progress.state), [self.candidate_url])
            fresh = self.fresh_workspace()
            prepare_source_media(BuildProgress(self.payload), fresh)
            self.assertEqual(fresh.files()[entry["path"]], self.large)
            self.recovery_transport.assert_called_once_with(self.candidate_url)
            compare.assert_called_once()
            self.assertEqual(read.call_count, 2)
        original = database.session.get(WebsiteImageQuality, (self.customer.id, self.small_sha, image_quality_policy))
        self.assertEqual(original.assessment, {"kind": "ICON", "decision": "AUTHENTIC_REQUIRED"})
        self.assertIsNone(original.content)

    def test_rejected_visual_identity_does_not_unlock_recovery_or_repeat_its_request(self):
        negative = {**self.comparison, "factual_content_preserved": False, "findings": ["Different logo"]}
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=negative) as compare,
            patch("app.source_image_variant_evidence.image_quality_call") as read,
        ):
            for _ in range(2):
                with self.assertRaises(SourceFunctionUnavailable):
                    prepare_source_media(self.progress, self.workspace)
            self.recovery_transport.assert_called_once()
            compare.assert_called_once()
            read.assert_not_called()
        self.assertEqual(recovered_quality_urls(self.progress.state), [])
        self.assertEqual(self.progress.state["source_quality_recovery"][self.url]["status"], "REJECTED")

    def test_interrupted_verification_resumes_the_exact_persisted_candidate_without_a_second_download(self):
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", side_effect=CodexUnavailable("Interrupted")),
            self.assertRaises(CodexUnavailable),
        ):
            prepare_source_media(self.progress, self.workspace)
        self.assertEqual(self.progress.state["source_quality_recovery"][self.url]["status"], "CAPTURED")
        with (
            patch("app.source_image_variant_evidence.assess_variant_comparison", return_value=self.comparison),
            patch("app.source_image_variant_evidence.image_quality_call", return_value=self.information),
        ):
            progress = BuildProgress(self.payload)
            prepare_source_media(progress, self.fresh_workspace())
            self.assertEqual(progress.state["media_library"][0]["url"], self.candidate_url)
        self.recovery_transport.assert_called_once()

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
