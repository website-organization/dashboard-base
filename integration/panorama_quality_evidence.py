from types import SimpleNamespace

from app.original_evidence import original_panorama_quality
from integration.support import IntegrationCase


class PanoramaQualityEvidenceCases(IntegrationCase):
    def test_page_evidence_excludes_foreign_faces_and_changed_source_identity(self):
        page = {"panoramas": [{"scenes": [{"faces": ["https://own.example.invalid/face"]}]}]}
        own = {"url": "https://own.example.invalid/face", "status": "BLOCKED", "reason": "Own incomplete factual image"}
        foreign = {"url": "https://other.example.invalid/face", "status": "PASSED"}
        build = SimpleNamespace(review={"panorama_quality": {"source_sha256": "a" * 64, "policy": 1008, "items": [own, foreign]}})
        evidence = original_panorama_quality(build, page, "a" * 64)
        self.assertEqual(evidence, {"policy": 1008, "items": [own], "total": 1, "ready": 0})
        self.assertIsNone(original_panorama_quality(build, page, "b" * 64))
        self.assertIsNone(original_panorama_quality(build, {}, "a" * 64))
