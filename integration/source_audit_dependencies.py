import copy
import hashlib
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteSourceResource
from app.source_audit_dependencies import observed_original_dependencies
from app.source_audit_execution import prepare_original_audit
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_resource_inventory import original_resource_index
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class OriginalDependencyCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, self.requests, self.responses = original_audit_fixture(self)
        self.address = self.progress.state["source"]["source_url"] + "lazy.js"
        self.content = b"document.documentElement.dataset.originalDependency='loaded'"
        self.unavailable = False

    def submit(self):
        with self.assertRaises(JobDeferred) as result:
            prepare_original_audit(self.progress)
        self.assertEqual(result.exception.reason, "SOURCE_AUDIT_PENDING")

    def proof(self, status="MISSING"):
        proof = original_audit_proof(self.progress, self.responses)
        for view in proof["views"]:
            view["requests"].append(
                {
                    "url": self.address,
                    "method": "GET",
                    "resource_type": "script",
                    "status": status,
                    "sha256": hashlib.sha256(self.content).hexdigest() if status == "ARCHIVED" else None,
                }
            )
        return proof

    def collect(self, urls, archive):
        self.assertEqual(urls, [self.address])
        if self.unavailable:
            return [{"url": self.address, "status": "UNAVAILABLE", "http_status": 404, "reason": "Originaldatei fehlt"}]
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            capture_source_response(self.address, self.address, "text/javascript", self.content)
        return [
            {
                "url": self.address,
                "status": "CAPTURED",
                "final_url": self.address,
                "sha256": hashlib.sha256(self.content).hexdigest(),
                "bytes": len(self.content),
                "content_type": "text/javascript",
                "content_disposition": "",
            }
        ]

    def discover(self):
        self.submit()
        self.initial = copy.deepcopy(self.progress.state["original_audit"])
        publish_original_audit_proof(self.progress, self.responses, self.proof())
        with (
            patch("app.source_resource_preparation.collect_public_resources", side_effect=self.collect) as collect,
            self.assertRaises(JobDeferred) as result,
        ):
            prepare_original_audit(self.progress)
        self.assertEqual(result.exception.reason, "SOURCE_AUDIT_DEPENDENCIES")
        self.assertEqual(collect.call_count, 1)
        self.progress = BuildProgress({"build_id": self.build.id})

    def test_observed_dependency_is_archived_with_provenance_and_original_page_is_replayed_after_restart(self):
        self.discover()
        observation = self.progress.state["original_dependencies"][0]
        self.assertEqual(observation["widths"], [1440, 390])
        self.assertEqual(observation["audit_id"], self.initial["current"]["id"])
        self.assertEqual(database.session.query(WebsiteSourceResource).filter_by(url=self.address).one().content, self.content)
        self.assertFalse((self.requests / (self.initial["id"] + ".original")).exists())
        self.submit()
        audit = self.progress.state["original_audit"]
        self.assertNotEqual(audit["archive"]["sha256"], self.initial["archive"]["sha256"])
        self.assertEqual(audit["dependency_rounds"], {"0": 1})
        self.assertEqual(audit["attempts"], {"0": 1})
        publish_original_audit_proof(self.progress, self.responses, self.proof("ARCHIVED"))
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=AssertionError("Repeated download")):
            result = prepare_original_audit(self.progress)
        self.assertTrue(result["complete"])
        self.assertEqual(result["pages"]["0"]["findings"], [])
        self.assertFalse(result["original_inventory_approved"])
        index = original_resource_index(self.progress.state["source"], self.progress.state["original_dependencies"])
        self.assertIn("browser_runtime", next(entry for entry in index if entry["url"] == self.address)["references"]["0"])

    def test_unavailable_observed_dependency_remains_a_gap_without_repeated_downloads_or_false_approval(self):
        self.unavailable = True
        self.discover()
        self.assertEqual(self.progress.state["original_resources"]["responses"][self.address]["http_status"], 404)
        self.submit()
        publish_original_audit_proof(self.progress, self.responses, self.proof())
        with patch("app.source_resource_preparation.collect_public_resources", side_effect=AssertionError("Repeated download")):
            result = prepare_original_audit(self.progress)
        self.assertTrue(result["complete"])
        self.assertEqual({finding["kind"] for finding in result["pages"]["0"]["findings"]}, {"RESOURCE_MISSING"})
        self.assertFalse(result["original_inventory_approved"])

    def test_only_observed_same_source_static_reads_are_discovered_and_changed_provenance_is_rejected(self):
        self.submit()
        state = self.progress.state["original_audit"]
        proof = self.proof()
        request = proof["views"][0]["requests"][-1]
        for changed in [{"method": "POST"}, {"resource_type": "xhr"}, {"url": "https://foreign.example.invalid/lazy.js"}]:
            view = copy.deepcopy(proof["views"][0])
            view["requests"] = [{**request, **changed}]
            self.assertIsNone(observed_original_dependencies(self.progress, state, state["current"], [(view, b"")]))
        observations = observed_original_dependencies(self.progress, state, state["current"], [(proof["views"][0], b"")])
        for changed in [{"source_sha256": "0" * 64}, {"document_sha256": "0" * 64}, {"page_index": True}, {"widths": [True]}]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                original_resource_index(self.progress.state["source"], [{**observations[0], **changed}])
        view = copy.deepcopy(proof["views"][0])
        del view["requests"][-1]["resource_type"]
        with self.assertRaises(ValueError):
            observed_original_dependencies(self.progress, state, state["current"], [(view, b"")])
