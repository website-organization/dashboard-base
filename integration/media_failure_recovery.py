from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.pipeline_check_collection import collect_check
from app.source_archive_image_inputs import archived_image_input
from app.source_function_inventory import inventory_digest
from app.source_media_preparation import prepare_original_media
from app.website_media_orders import require_media_bindings
from app.website_media_phase import prepare_media_phase
from app.website_project_agents import phase_agent_instructions
from integration.admin_change_phase_fixtures import AdminChangePhaseCase


class MissingArchiveRecoveryCases(TestCase):
    def test_missing_archive_is_documented_without_fetching_or_failing_the_phase(self):
        url = "https://own.invalid/missing.png"
        progress = SimpleNamespace(state={"source": {"pages": []}}, verify=lambda **values: None)
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)

        def cached(progress, issues):
            collect_check("original_image", url, lambda: archived_image_input({}, {}, (url, False, None, False)), issues)
            return []

        with (
            patch("app.source_media_preparation.cached_source_images", side_effect=cached),
            patch("app.source_media_preparation.original_display_receipts", return_value={}),
            patch("app.media_process.collect_public_media", side_effect=AssertionError("Keine erneuten Abrufe")),
        ):
            prepare_original_media(progress, SimpleNamespace())
        self.assertEqual(len(progress.state["media_unavailable"]), 1)
        self.assertEqual(progress.state["media_unavailable"][0]["path"], url)
        self.assertEqual(progress.state["media_library"], [])


class FailedMediaRecoveryCases(AdminChangePhaseCase):
    def test_failed_attempt_and_missing_source_allow_implementation_without_a_second_attempt(self):
        source = self.site / "original.png"
        orders = [
            {"original_reference": reference, "source_urls": [url], "action": "ENHANCE", "instruction": "KI-Schärfung", "expected_result": "Schärfer"}
            for reference, url in (("own", "https://own.invalid/own.png"), ("missing", "https://own.invalid/missing.png"))
        ]
        stages = {
            name: {"round": 1, "status": "COMPLETED", "data": data, "data_sha256": inventory_digest(data)}
            for name, data in (("DESIGN", {}), ("MAPPING", {"media_orders": orders}))
        }
        self.progress.state.update(website_planning=stages, media_library=[{"path": source.name, "url": orders[0]["source_urls"][0]}])
        self.progress.state["pipeline"].update(round=1, policy=6)
        root = self.site.parent / "media-test-input"
        root.mkdir(exist_ok=True)
        workspace = SimpleNamespace(site=self.site, root=root, receive_media=lambda value: None)
        with (
            patch("app.website_media_phase.prepare_project_materials"),
            patch("app.website_media_phase.run_round_action"),
            patch("app.website_media_phase.run_media_goal", side_effect=OSError("Einmaliger Bildwerkzeugausfall")) as model,
            patch("app.website_media_phase.project_agent_instructions", return_value=phase_agent_instructions(9)),
            patch("app.website_media_parallel.record_round_action"),
            patch("app.website_media_parallel.check_process_job"),
        ):
            prepare_media_phase(self.progress, workspace)
            self.assertEqual(model.call_count, 1)
            prepare_media_phase(self.progress, workspace)
            self.assertEqual(model.call_count, 1)
        bindings = self.progress.state["prepared_media_bindings"]
        require_media_bindings(orders, bindings)
        self.assertEqual({binding["status"] for binding in bindings}, {"ORIGINAL", "UNAVAILABLE"})
        records = self.progress.state["media_preparation"]["media"]
        self.assertTrue(all(record["status"] == "SKIPPED" for record in records.values()))
        self.assertTrue(any("Einmaliger" in record["error"] for record in records.values()))
        self.assertEqual(Path(source).read_bytes(), self.original)
