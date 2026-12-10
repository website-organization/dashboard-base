from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.original_catalogue_items import OriginalCatalogue
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_audit_reconciliation import reconcile_original_view
from app.source_rendered_forms import validated_rendered_forms
from app.test_cases.source_fixtures import source_page
from app.website_capture_findings import capture_findings
from app.website_capture_reconciliation import reconcile_capture_findings
from app.website_mapping_functions import original_mapping_functions


class SourceRenderedFormCases(TestCase):
    def fixture(self):
        url = "https://own.example.invalid/contact"
        source = {"source_url": url, "pages": [source_page('<p>Own initial source</p><div id="form-host"></div>', url)]}
        markup = (
            '<form id="contact" action="/send" method="post"><input name="email" type="email" required maxlength="80">'
            '<select name="subject"><option value="a">Anfrage</option><option value="b" selected>Termin</option></select>'
            '<textarea name="message" required>Own initial value</textarea><button type="submit">Absenden</button></form>'
        )
        parsed = source_page(markup, url)
        controls = [{key: entry[key] for key in ("tag", "attributes", "text")} for entry in parsed["interactive_elements"]]
        index = next(index for index, control in enumerate(controls) if control["tag"] == "form")
        document = {
            "title": "",
            "language": "",
            "texts": source["pages"][0]["text"] + parsed["text"],
            "links": [],
            "media": [],
            "frames": [],
            "controls": controls,
            "forms": [{"control": index, "controls": list(range(len(controls))), "markup": markup, "private_values_removed": True}],
        }
        view = {"width": 1440, "document": document, "requests": [], "errors": [], "interactions": {"scope": "FUNCTION_INTENT"}}
        return source, document, view

    def test_dynamic_form_contract_preserves_fields_constraints_options_and_original_position_mapping(self):
        source, document, view = self.fixture()
        original = deepcopy(source)
        catalogue = OriginalCatalogue()
        catalogue.source_inventory(source)
        catalogue.source_page(source["pages"][0], 0)
        catalogue.rendered_view(0, 1440, document, source["source_url"])
        recorded = catalogue.result()
        projection = native_original_projection(source, recorded)
        self.assertEqual(projection["issues"], [])
        projected = apply_original_projection(source, projection)
        self.assertEqual(source, original)
        form = projected["pages"][0]["forms"][0]
        self.assertEqual((form["action"], form["method"]), ("https://own.example.invalid/send", "post"))
        fields = {field["name"]: field for field in form["fields"]}
        self.assertEqual((fields["email"]["required"], fields["email"]["maxlength"]), (True, "80"))
        self.assertEqual([option["value"] for option in fields["subject"]["options"]], ["a", "b"])
        self.assertTrue(fields["subject"]["options"][1]["selected"])
        self.assertEqual(fields["message"]["value"], "Own initial value")
        functions = original_mapping_functions(source, recorded)
        self.assertEqual(sum(function["kind"] == "FORM" for function in functions), 1)
        self.assertTrue(all(function["original_positions"] for function in functions))
        findings = reconcile_original_view(source["pages"][0], view)
        state = {"source": source, "original_audit": {"pages": {"0": {"findings": [{**entry, "width": 1440} for entry in findings]}}}}
        progress = SimpleNamespace(build_id=1, context={"round": 1}, state=state)
        progress.save = lambda stage, **values: state.update(values)
        with (
            patch("app.website_capture_reconciliation.stored_original_audit"),
            patch("app.website_capture_reconciliation.original_audit_rows", return_value=[SimpleNamespace(width=1440, proof={"view": view})]),
        ):
            resolved = reconcile_capture_findings(progress, {"source": source, "functions": functions}, recorded, capture_findings(state))
        self.assertTrue(resolved)
        self.assertEqual([finding for finding in resolved if finding["status"] != "RESOLVED"], [])

    def test_missing_fields_or_wrong_form_and_unredacted_contracts_are_rejected(self):
        source, document, _ = self.fixture()
        record = document["forms"][0]
        for change in [
            {"controls": [record["control"]]},
            {"control": len(document["controls"]) - 1},
            {"private_values_removed": False},
            {"markup": record["markup"].replace('action="/send"', 'action="https://foreign.example.invalid/"')},
            {"markup": record["markup"].replace('method="post"', 'method="get"')},
        ]:
            changed = deepcopy(document)
            changed["forms"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validated_rendered_forms(changed, source["source_url"])

    def test_browser_normalized_root_slash_matches_original_action_without_losing_query_or_target(self):
        source, document, _ = self.fixture()
        index = document["forms"][0]["control"]
        document["controls"][index]["attributes"]["action"] = "https://own.example.invalid"
        markup = document["forms"][0]["markup"].replace('action="/send"', 'action="https://own.example.invalid/"')
        document["forms"][0]["markup"] = markup
        self.assertEqual(len(validated_rendered_forms(document, source["source_url"])), 1)
        for action in ["https://own.example.invalid/?other=1", "https://foreign.example.invalid/", "https://own.example.invalid/send"]:
            document["forms"][0]["markup"] = markup.replace('action="https://own.example.invalid/"', 'action="' + action + '"')
            with self.subTest(action=action), self.assertRaises(ValueError):
                validated_rendered_forms(document, source["source_url"])
