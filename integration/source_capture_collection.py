from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.job_capture_findings import capture_finding_identity
from app.job_capture_page import capture_page
from app.source_capture_policy import collected_original_catalogue
from app.source_function_inventory import inventory_digest
from app.source_view_observations import collect_original_view
from app.test_cases.source_fixtures import source_page
from app.website_capture_findings import capture_findings
from app.website_project_phase_execution import execute_project_phase


class SourceCaptureCollectionCases(TestCase):
    def fixture(self):
        page = source_page("<p>Own source content</p>", "https://own.example.invalid/")
        document = {
            "title": "Different observed title",
            "language": "en",
            "texts": ["Additional observed content"],
            "links": [{"url": "https://own.example.invalid/contact", "text": "Contact"}],
            "controls": [{"tag": "button", "attributes": {"onclick": "openGallery()"}, "text": "Gallery"}],
            "media": [],
            "frames": [],
        }
        view = {
            "document": document,
            "errors": ["ORIGINAL_SCRIPT_ERROR: Own external widget unavailable"],
            "requests": [
                {"method": "GET", "url": "https://own.example.invalid/widget.js", "status": "MISSING", "sha256": None, "resource_type": "script"}
            ],
        }
        summary = {"capture_scope": "FUNCTION_INTENT", "intent_complete": True, "findings": collect_original_view(page, view)}
        summary["findings"].append({"kind": "RENDERED_CONTROL_NOT_CAPTURED", "value": document["controls"][0]})
        state = {"source_intent_policy": 1, "source": {"pages": [page]}, "original_audit": {"pages": {"0": summary}}}
        return page, view, state

    def test_collection_keeps_observed_content_without_html_browser_comparison_findings(self):
        page, view, _ = self.fixture()
        original = deepcopy(view)
        findings = collect_original_view(page, view)
        self.assertEqual({entry["kind"] for entry in findings}, {"RESOURCE_MISSING", "RENDER_ERROR"})
        self.assertEqual(view, original)
        self.assertEqual(view["document"]["texts"], ["Additional observed content"])
        malformed = deepcopy(view)
        malformed["document"]["links"] = [{"url": 42, "text": "Own invalid URL"}]
        with self.assertRaises(ValueError):
            collect_original_view(page, malformed)

    def test_old_comparison_findings_do_not_mark_collected_page_red_and_capture_failures_stay_visible(self):
        page, _, state = self.fixture()
        state["original_capture_reconciliation"] = {"source_sha256": "own-stale-value"}
        self.assertEqual(capture_finding_identity(state), {})
        status, _, _, notes = capture_page(page, 0, "index.html", state, {})
        self.assertEqual(status, "COMPLETED")
        self.assertTrue(all(note.startswith("Dokumentiert") for note in notes))
        findings = capture_findings(state)
        self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})
        self.assertNotIn("RENDERED_CONTROL_NOT_CAPTURED", {finding["kind"] for finding in findings})
        state["original_audit"]["failures"] = {"0": {"reason": "Own browser process crashed"}}
        self.assertEqual(capture_page(page, 0, "index.html", state, {})[0], "FAILED")
        self.assertIn("OPEN", {finding["status"] for finding in capture_findings(state)})

    def test_unavailable_original_pages_files_and_styles_remain_documented_without_invented_success(self):
        _, _, state = self.fixture()
        state["source"]["unavailable_pages"] = [{"url": "https://own.example.invalid/missing", "status": None, "reason": "Own DNS failure"}]
        state["source"]["capture_findings"] = ["https://own.example.invalid/: styles: Own stylesheet DNS failure"]
        state["original_resources"] = {"responses": {"https://own.example.invalid/file.jpg": {"status": "UNAVAILABLE", "http_status": 503}}}
        findings = capture_findings(state)
        self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})
        self.assertEqual(state["source"]["unavailable_pages"][0]["reason"], "Own DNS failure")
        self.assertEqual(state["original_resources"]["responses"]["https://own.example.invalid/file.jpg"]["status"], "UNAVAILABLE")

    def test_known_script_fetch_limits_are_documented_and_real_capture_failures_remain_open(self):
        messages = [
            "scripts: Website-Verbindung nicht verfügbar",
            "scripts: Website konnte nicht vollständig eingelesen werden",
            "panoramas: Originalskripte noch nicht vollständig erfasst",
            "catalogs: Originalskripte noch nicht vollständig erfasst",
            "maps: Originalskripte noch nicht vollständig erfasst",
        ]
        source = {"capture_findings": ["https://own.example.invalid/: " + message for message in messages]}
        state = {"source_intent_policy": 1, "source": source}
        original = deepcopy(source)
        findings = capture_findings(state)
        self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})
        self.assertEqual({finding["classification"] for finding in findings}, {"CAPTURE_LIMITATION"})
        self.assertEqual([finding["evidence"] for finding in findings], source["capture_findings"])
        self.assertEqual(source, original)
        self.assertEqual({finding["status"] for finding in capture_findings({"source": source})}, {"OPEN"})
        source["capture_findings"].append("https://own.example.invalid/: scripts: Own parser failed")
        source["capture_pending"] = ["https://own.example.invalid/pending"]
        state["original_audit"] = {"failures": {"0": {"reason": "Own browser crashed"}}}
        self.assertEqual(sum(finding["status"] == "OPEN" for finding in capture_findings(state)), 3)

    def test_partial_original_screenshot_is_documented_without_losing_rendered_content(self):
        page, view, state = self.fixture()
        view["errors"] = ["ORIGINAL_FULL_PAGE_SCREENSHOT_UNAVAILABLE: Nur sichtbarer Seitenausschnitt aufgenommen."]
        state["original_audit"]["pages"]["0"]["findings"] = collect_original_view(page, view)
        findings = capture_findings(state)
        self.assertEqual({finding["status"] for finding in findings}, {"DOCUMENTED"})
        self.assertTrue(any("ORIGINAL_FULL_PAGE_SCREENSHOT_UNAVAILABLE" in finding["evidence"] for finding in findings))
        self.assertEqual(view["document"]["texts"], ["Additional observed content"])
        self.assertEqual(len(view["document"]["controls"]), 1)

    def test_capture_phase_skips_comparison_and_its_model_classification(self):
        _, _, state = self.fixture()
        state.update(pipeline={"round": 1, "policy": 6, "rounds": [{"number": 1, "phases": {"0": {}}}]}, phase_results={})
        scoped = SimpleNamespace(state=state, context={"instructions": []}, changed={})
        progress = SimpleNamespace(build_id=1, state=state, save=lambda stage, **values: state.update(values))
        data = {"source": state["source"], "functions": []}
        workspace = SimpleNamespace(select_phase=lambda number, phase: None)
        with (
            patch("app.website_project_phase_execution.pipeline_phase"),
            patch("app.website_project_phase_execution.WebsitePhaseProgress", return_value=scoped),
            patch("app.website_project_phase_execution.project_agent_instructions", return_value="Own collection-only capture"),
            patch("app.website_project_phase_execution.initial_iteration_phase", return_value=data),
            patch("app.website_project_phase_execution.reconcile_capture_findings", side_effect=AssertionError("Unexpected comparison")),
            patch("app.website_project_phase_execution.classify_original_failures", side_effect=AssertionError("Unexpected model call")),
            patch("app.website_project_phase_execution.record_iteration_result"),
            patch("app.website_project_phase_execution.finish_pipeline_phase"),
        ):
            result = execute_project_phase(progress, workspace, None, 0)
        self.assertEqual(result["data"]["source"], state["source"])
        self.assertTrue(all(finding["status"] == "DOCUMENTED" for finding in result["findings"]))

    def test_prior_catalogues_keep_original_data_and_remove_comparison_tasks_without_mutating_archives(self):
        origins = [{"page": 0, "collection": "rendered", "field": "controls", "position": 0, "width": 1440}]
        catalogue = {
            "items": [
                {"id": "own-control", "kind": "RENDERED_CONTROL", "source": {"tag": "button"}, "origins": origins},
                {"id": "own-comparison", "kind": "FINDING", "source": {"kind": "RENDERED_CONTROL_NOT_CAPTURED"}, "origins": origins},
                {"id": "own-observation", "kind": "FINDING", "source": {"kind": "RESOURCE_MISSING"}, "origins": origins},
            ],
            "references": 3,
        }
        before = inventory_digest(catalogue)
        filtered = collected_original_catalogue(catalogue)
        self.assertEqual([item["id"] for item in filtered["items"]], ["own-control"])
        self.assertEqual(filtered["references"], 1)
        self.assertEqual(inventory_digest(catalogue), before)
