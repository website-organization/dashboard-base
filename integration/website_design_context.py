import json
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.original_catalogue_items import OriginalCatalogue
from app.source_brief import compact_source, expanded_source
from app.test_cases.source_fixtures import source_page
from app.website_design import prepare_website_design
from app.website_design_context import design_original_context


class WebsiteDesignContextCases(TestCase):
    def fixture(self):
        page = source_page(
            '<title>Kontakt</title><p>Vollständiger Datenschutztext</p><img src="/portrait.jpg" alt="Anbieter">'
            '<a href="mailto:kontakt@example.invalid">E-Mail</a><button type="button">Menü</button>'
            '<script src="/library.js"></script><script>window.technicalSecret = 42;</script>'
        )
        source = {"source_url": page["url"], "pages": [page]}
        catalogue = OriginalCatalogue()
        catalogue.source_inventory(source)
        catalogue.source_page(page, 0)
        rendered = source_page('<p>Nur im Browser sichtbare Öffnungszeiten</p><form action="/send"><input name="email"></form>')
        controls = [{key: entry[key] for key in ("tag", "attributes", "text")} for entry in rendered["interactive_elements"]]
        document = {
            "title": "Kontakt",
            "language": "de",
            "frames": [],
            "texts": rendered["text"],
            "links": [],
            "media": [],
            "controls": controls,
            "forms": [
                {
                    "control": 0,
                    "controls": list(range(len(controls))),
                    "markup": '<form action="/send"><input name="email"></form>',
                    "private_values_removed": True,
                }
            ],
        }
        catalogue.rendered_view(0, 1440, document, page["url"])
        materials = {
            "prepared_visuals": [{"technical_archive": "large duplicated metadata"}],
            "original_resource_texts": {"library.js": "huge library body"},
            "original_image_information": [{"url": page["media"][0]["url"], "texts": ["Bildbeschriftung"]}],
            "original_download_information": [{"url": "https://own-source.example.invalid/brochure.pdf"}],
        }
        return {"source": compact_source(source)}, catalogue.result(), materials

    def test_design_keeps_complete_content_and_browser_functions_without_duplicate_technical_archives(self):
        state, catalogue, materials = self.fixture()
        original = deepcopy((state, catalogue, materials))
        result = design_original_context(state, catalogue, materials)
        source = expanded_source(result["capture"]["source"])
        page = source["pages"][0]
        self.assertIn("Vollständiger Datenschutztext", page["text"])
        self.assertIn("Nur im Browser sichtbare Öffnungszeiten", page["text"])
        self.assertEqual(page["forms"][0]["fields"][0]["name"], "email")
        self.assertEqual(page["forms"][0]["action"], "https://own-source.example.invalid/send")
        self.assertEqual(page["links"], state["source"]["pages"][0]["links"])
        self.assertEqual(page["media"], state["source"]["pages"][0]["media"])
        self.assertTrue(any(control["text"] == "Menü" for control in page["interactive_elements"]))
        self.assertEqual(result["materials"]["original_image_information"], materials["original_image_information"])
        self.assertEqual(result["materials"]["original_download_information"], materials["original_download_information"])
        for excluded in ["technicalSecret", "huge library body", "technical_archive", '"catalogue"', '"scripts"']:
            self.assertNotIn(excluded, json.dumps(result))
        self.assertEqual((state, catalogue, materials), original)

    def test_both_design_steps_get_reduced_input_while_mapping_retains_complete_materials(self):
        state, catalogue, materials = self.fixture()
        stage = {"status": "PENDING"}
        state["website_planning"] = {"DESIGN": stage}
        progress = SimpleNamespace(state=state, brief={"request": "Modernisieren"}, build_id=1)
        workspace = SimpleNamespace(fingerprint=lambda: "unchanged")
        with (
            patch("app.website_design.project_agent_instructions", return_value="rules"),
            patch("app.website_design.load_original_catalogue", return_value=catalogue),
            patch("app.website_design.original_planning_materials", return_value=materials),
            patch("app.website_design.begin_stage", return_value=stage),
            patch("app.website_design.store_planning_materials") as store,
            patch("app.website_design.design_visual_inputs", return_value=({"design_images": ["original"]}, [b"pixels"])),
            patch("app.website_design.prepare_design_value", return_value={"assessment": "value"}) as assessment,
            patch("app.website_design.record_round_action"),
            patch("app.website_design.planning_response", return_value={}) as response,
            patch("app.website_design.validate_design", return_value={}),
            patch("app.website_design.finish_stage"),
        ):
            prepare_website_design(progress, workspace, [])
        store.assert_called_once_with(progress, materials)
        context = assessment.call_args.args[2]
        self.assertNotIn("catalogue", context)
        self.assertNotIn("prepared_visuals", context["materials"])
        self.assertEqual(response.call_args.args[3], {**context, "approved_value_assessment": {"assessment": "value"}})
        self.assertEqual(assessment.call_count, 1)
        self.assertEqual(response.call_count, 1)
        self.assertEqual(response.call_args.kwargs["image_catalogue"], [b"pixels"])
