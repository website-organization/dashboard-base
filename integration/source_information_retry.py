from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.agent_errors import CodexTimeout
from app.database import database
from app.job_action_required import JobActionRequired
from app.models import WebsiteImageQuality
from app.source_image_information import source_image_information
from app.website_generation import generate_website
from integration.media_cache_fixtures import MediaCacheCase, own_image


class SourceInformationRetryCases(MediaCacheCase):
    def boundaries(self, stack, assets):
        for name in [
            "prepare_source_resources",
            "prepare_linked_booklets",
            "prepare_booklet_browser",
            "prepare_model_viewer_documents",
            "prepare_model_assets",
            "prepare_model_labels",
            "prepare_model_browser",
            "prepare_original_audit",
            "prepare_map_menu_browser",
            "prepare_original_catalogue",
            "prepare_original_downloads",
            "check_source_functions",
            "transferred_source",
        ]:
            stack.enter_context(patch("app.source_initial_media." + name))
        stack.enter_context(
            patch(
                "app.source_initial_media.prepare_original_information",
                side_effect=lambda progress: source_image_information(progress, assets, {asset.source_url for asset in assets}, {}),
            )
        )
        for name in ["inherit_form_backend", "require_original_rebuild_plan", "prepare_initial_media"]:
            stack.enter_context(patch("app.website_pipeline_preparation." + name))
        stack.enter_context(patch("app.website_pipeline_preparation.shared_function_components", return_value={}))
        stack.enter_context(patch("app.website_pipeline_preparation.prepare_rebuild_plans", return_value={"materials": {}}))
        for name in [
            "restore_cached_media",
            "prepare_panorama_bindings",
            "prepare_catalog_bindings",
            "prepare_map_bindings",
            "prepare_interaction_bindings",
            "prepare_source_links",
        ]:
            stack.enter_context(patch("app.website_generation." + name))
        stack.enter_context(patch("app.website_generation.check_built_sources", return_value={}))
        return SimpleNamespace(site=self.directory / "absent-site", root=self.directory, prepare=Mock())

    def test_disagreement_retries_next_round_with_evidence_and_only_rereads_unconfirmed_image(self):
        first = self.cache()
        second = self.cache("media/second.png", "https://own.example.invalid/second.png", own_image((20, 30, 40)))
        a, b = first.source_sha256, second.source_sha256
        stable = {"kind": "TEXT_GRAPHIC", "texts": ["Firma", "Telefon 123"], "uncertain": False}
        correct = {**stable, "texts": ["Rathenaustr. 6-8"]}
        wrong = {**stable, "texts": ["Rathausstr. 6-8"]}
        responses = [
            {a: stable, b: wrong},
            {a: stable, b: correct},
            {b: wrong},
            {b: correct},
            {b: correct},
            {b: correct},
        ]
        calls = []

        def read(images, prompt, schema):
            index = len(calls)
            calls.append((len(images), prompt))
            if index == 4:
                self.assertEqual(self.progress.state["pipeline"]["round"], 2)
                self.assertEqual(database.session.query(WebsiteImageQuality).one().source_sha256, a)
                self.assertIn(b, self.progress.state["source_information_findings"])
                self.assertIn("Rathausstr.", prompt)
            return {"images": responses[index]}

        with ExitStack() as stack:
            repository = self.boundaries(stack, [first, second])
            stack.enter_context(patch("app.source_image_information.image_quality_call", side_effect=read))
            generate_website(self.progress, repository, self.directory)
        self.assertEqual([size for size, _ in calls], [2, 2, 1, 1, 1, 1])
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 2)
        self.assertEqual(self.progress.state["stage"], "PREPARED")
        self.assertEqual(self.progress.state["source_information_findings"], {})
        self.assertIsNone(self.progress.state["feedback"])
        rounds = self.progress.state["pipeline"]["rounds"]
        self.assertEqual([entry["number"] for entry in rounds], [1, 2])
        self.assertEqual(rounds[0]["phases"]["0"]["status"], "FAILED")
        evidence = rounds[0]["findings"]["issues"][0]["evidence"]
        self.assertEqual(evidence["source_sha256"], b)
        self.assertEqual(evidence["readings"], [wrong, correct])
        self.assertEqual(rounds[1]["phases"]["0"]["status"], "PASSED")

    def test_provider_outage_still_blocks_instead_of_becoming_an_image_correction(self):
        asset = self.cache()
        with ExitStack() as stack:
            repository = self.boundaries(stack, [asset])
            stack.enter_context(patch("app.source_image_information.image_quality_call", side_effect=CodexTimeout("Own timeout")))
            with self.assertRaises(JobActionRequired):
                generate_website(self.progress, repository, self.directory)
        self.assertEqual(self.progress.state["pipeline"]["status"], "BLOCKED")
        self.assertEqual(self.progress.state["pipeline"]["round"], 1)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
