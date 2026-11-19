import copy
import hashlib
from unittest.mock import patch

from app.agent_errors import CodexExecutionError
from app.database import database
from app.image_quality_cache import selected_image
from app.image_quality_protocol import quality_result
from app.media_process import MediaUnavailable
from app.models import WebsiteImageQuality
from app.source_media_preparation import prepare_source_media
from app.source_preservation import SourceFunctionUnavailable
from integration.image_quality import own_quality_image
from integration.media_cache_fixtures import MediaCacheCase


class TechnicalImageReconstructionCases(MediaCacheCase):
    def setUp(self):
        super().setUp()
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        self.content = self.remote_content = own_quality_image((128, 256))
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.sharp = own_quality_image((1024, 2048))
        self.sharp_digest = hashlib.sha256(self.sharp).hexdigest()
        self.uncertain, self.changed = False, False
        self.information = {"kind": "VISUAL_CONTENT", "texts": ["OwnController 1", "12.5 °C"], "uncertain": False}
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]}, media_plan=[])

    def read(self, images, prompt, schema):
        digest, definition = next(iter(schema["properties"]["images"]["properties"].items()))
        if "decision" in definition["properties"]:
            self.assertIn("candidate images", prompt)
            return {"images": {digest: {"decision": "KEEP", "kind": "TECHNICAL"}}}
        information = copy.deepcopy(self.information)
        information["uncertain"] = self.uncertain
        if digest == self.sharp_digest:
            self.assertIn("candidate images", prompt)
            if self.changed:
                information["texts"][-1] = "99.0 °C"
        return {"images": {digest: information}}

    def prepare(self):
        classification = {"images": {self.digest: {"decision": "REBUILD", "kind": "TECHNICAL"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=classification),
            patch("app.technical_image_reconstruction.image_quality_call", side_effect=self.read) as audit,
            patch("app.technical_image_reconstruction.restore_source_image", return_value=self.sharp) as restore,
        ):
            self.last_restore = restore
            prepare_source_media(self.progress, self.workspace)
        return audit, restore

    def test_fact_guided_reconstruction_persists_exact_evidence_and_revalidates_cached_image_and_information(self):
        audit, restore = self.prepare()
        self.assertEqual(audit.call_count, 5)
        restore.assert_called_once_with(self.content, (128, 256), facts=self.information)
        record = database.session.query(WebsiteImageQuality).one()
        entry = self.progress.state["media_library"][0]
        self.assertEqual(entry["quality"], "REBUILD")
        self.assertEqual(entry["source_information"], {"source_sha256": self.digest, **self.information})
        self.assertEqual(self.workspace.files()[entry["path"]], self.sharp)
        with patch("app.image_quality_cache.image_quality_call", side_effect=AssertionError("Repeated image audit")):
            prepare_source_media(self.progress, self.fresh_workspace())
        original = copy.deepcopy(record.assessment)
        for change in [
            {"sha256": "0" * 64},
            {"policy": True},
            {"size": [1024.0, 2048]},
            {"fidelity": {}},
            {"quality": {"decision": "REBUILD", "kind": "TECHNICAL"}},
        ]:
            record.assessment = {**original, "reconstruction": {**original["reconstruction"], **change}}
            with self.subTest(change=change), self.assertRaises(MediaUnavailable):
                selected_image(record, self.content)
        record.assessment = copy.deepcopy(original)
        record.assessment["reconstruction"]["candidate_information"]["texts"][-1] = "99.0 °C"
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Bildinformationen"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")

    def test_uncertain_original_information_blocks_before_generation_and_never_creates_accepted_cache(self):
        self.uncertain = True
        with self.assertRaises(SourceFunctionUnavailable):
            self.prepare()
        self.last_restore.assert_not_called()
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
        self.assertIn("Original-Bildlesungen", self.progress.state["source_image_failure"]["reason"])

    def test_changed_candidate_information_blocks_acceptance_despite_completed_generation(self):
        self.changed = True
        with self.assertRaisesRegex(SourceFunctionUnavailable, "stimmen nicht vollständig"):
            self.prepare()
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
        self.assertNotIn("source_media_version", self.progress.state)

    def test_malformed_cached_reconstruction_blocks_ready_shortcut_and_retains_visible_review_reason(self):
        self.prepare()
        record = database.session.query(WebsiteImageQuality).one()
        record.assessment = {**record.assessment, "reconstruction": None}
        database.session.commit()
        with self.assertRaisesRegex(SourceFunctionUnavailable, "Vollständiger technischer Bildnachweis fehlt"):
            prepare_source_media(self.progress, self.fresh_workspace())
        self.assertEqual(self.progress.state["stage"], "SOURCE_REVIEW")
        self.assertIsNone(self.progress.state["source_media_version"])

    def test_reconstruction_proposal_contract_is_separate_from_generic_photo_restoration(self):
        value = {"images": {self.digest: {"decision": "REBUILD", "kind": "TECHNICAL"}}}
        self.assertEqual(quality_result(value, [self.digest]), [{"decision": "REBUILD", "kind": "TECHNICAL"}])
        for kind in ["PHOTO", "PORTRAIT", "BANNER", "ICON", "OTHER"]:
            with self.subTest(kind=kind), self.assertRaises(CodexExecutionError):
                quality_result({"images": {self.digest: {"decision": "REBUILD", "kind": kind}}}, [self.digest])
