import json
from copy import deepcopy

from app.agent_prompt import agent_instructions
from app.form_feedback import compare_form_contracts, form_contract, form_repair_feedback
from app.source_preservation import check_source_preservation, form_signature
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.website_validation import SiteValidationError


class FormRepairCases(SourceCase):
    def test_form_repair_comparison_preserves_defaults_order_and_duplicate_fields_without_mutation(self):
        expected = source_page(
            '<form><input name="own" value="private-default"><input name="own" value="private-default"><input name="other"></form>'
        )["forms"][0]
        original = deepcopy(expected)
        candidate = deepcopy(expected)
        candidate["fields"].reverse()
        minimal = {key: value for key, value in candidate.items() if key not in {"enctype", "requires_session"}}
        self.assertEqual(form_contract(minimal), form_contract(candidate))
        self.assertEqual(form_signature(minimal), form_signature(expected))
        self.assertEqual(compare_form_contracts(expected, candidate)["field_changes"], [])
        self.assertEqual(compare_form_contracts(expected, candidate)["form_attributes"], [])
        candidate["fields"].pop()
        result = compare_form_contracts(expected, candidate)
        self.assertEqual(result["field_changes"], [{"source_field": 1, "candidate_field": None, "attributes": ["missing"]}])
        self.assertEqual(expected, original)

    def test_form_repair_reports_exact_changed_properties_without_echoing_field_names_values_patterns_or_urls(self):
        html = (
            '<form action="https://private-source.invalid/send" method="post">'
            '<input name="private-field-name" type="number" value="4" min="1" max="9" required>'
            '<input name="private-checkbox" type="checkbox" checked>'
            '<select name="private-select"><option value="private-option">Privat</option></select></form>'
        )
        expected = source_page(html)["forms"][0]
        original = deepcopy(expected)
        for attribute, value in [
            ("action", "https://private-candidate.invalid/"),
            ("method", "get"),
            ("enctype", "text/plain"),
            ("requires_session", True),
        ]:
            with self.subTest(form_attribute=attribute):
                changed = {**deepcopy(expected), attribute: value}
                result = compare_form_contracts(expected, changed)
                self.assertEqual(result["form_attributes"], [attribute])
                self.assertEqual(result["field_changes"], [])
                self.assertNotIn("private-", json.dumps(result))
        for index, attribute, value in [
            (0, "name", "private-new-name"),
            (0, "type", "text"),
            (0, "value", "private-new-value"),
            (0, "required", False),
            (0, "disabled", True),
            (0, "min", "2"),
            (0, "max", "8"),
            (1, "checked", False),
            (2, "options", []),
        ]:
            with self.subTest(field_attribute=attribute):
                candidate = deepcopy(expected)
                candidate["fields"][index][attribute] = value
                result = compare_form_contracts(expected, candidate)
                self.assertEqual(result["form_attributes"], [])
                self.assertEqual(result["field_changes"], [{"source_field": index, "candidate_field": index, "attributes": [attribute]}])
                self.assertNotIn("private-", json.dumps(result))
        self.assertEqual(expected, original)

    def test_form_repair_bounds_field_details_and_identifies_missing_unexpected_and_closest_candidate_forms(self):
        for count in [7, 8, 9]:
            with self.subTest(changed_fields=count):
                expected = source_page("<form>" + "".join(f'<input name="own-{index}" value="before">' for index in range(count)) + "</form>")[
                    "forms"
                ][0]
                candidate = deepcopy(expected)
                for field in candidate["fields"]:
                    field["value"] = "after"
                result = compare_form_contracts(expected, candidate)
                self.assertEqual(len(result["field_changes"]), min(8, count))
                self.assertEqual(result["omitted_field_changes"], max(0, count - 8))
        expected = source_page('<form><input name="own"></form>')["forms"][0]
        with self.subTest(missing_form=True):
            self.assertEqual(
                form_repair_feedback(expected, [], 0), {"candidate_form_index": None, "form_attributes": ["missing"], "source_field_count": 1}
            )
        with self.subTest(unexpected_field=True):
            candidate = deepcopy(expected)
            candidate["fields"].append({"name": "extra-private", "type": "text"})
            self.assertEqual(
                compare_form_contracts(expected, candidate)["field_changes"],
                [{"source_field": None, "candidate_field": 1, "attributes": ["unexpected"]}],
            )
        with self.subTest(closest_form_after_reordering=True):
            other = source_page('<form method="post"><textarea name="foreign"></textarea></form>')["forms"][0]
            changed = {**deepcopy(expected), "action": "https://private-target.invalid/"}
            result = form_repair_feedback(expected, [other, changed], 0)
            self.assertEqual((result["candidate_form_index"], result["form_attributes"]), (1, ["action"]))
            self.assertNotIn("private-", json.dumps(result))

    def test_actual_source_parser_returns_precise_multi_page_form_feedback_and_still_rejects_until_original_contracts_match(self):
        form = '<form><input name="private-name" required value="private-value"><button>Senden</button></form>'
        source = {"pages": [source_page("<p>Start</p>"), source_page(form, "https://own-source.invalid/contact")]}
        before = deepcopy(source)
        self.files({"index.html": viewport + "Start", "pages/page-2.html": viewport + form.replace(" required", "")})
        with self.assertRaises(SiteValidationError) as failed:
            check_source_preservation(self.workspace, source)
        issue = next(item for item in failed.exception.feedback["issues"] if item["code"] == "original-form-changed")
        self.assertEqual((issue["source_page"], issue["form_index"], issue["path"]), (1, 0, "pages/page-2.html"))
        difference = issue["form_difference"]
        self.assertEqual(difference["form_attributes"], ["action"])
        self.assertEqual(difference["field_changes"], [{"source_field": 0, "candidate_field": 0, "attributes": ["required"]}])
        self.assertNotIn("private-", json.dumps(failed.exception.feedback))
        restored = form.replace("<form>", '<form action="https://own-source.invalid/contact">')
        self.files({"index.html": viewport + "Start", "pages/page-2.html": viewport + restored})
        result = check_source_preservation(self.workspace, source)
        self.assertEqual((result["original_forms"], result["form_submission"]), ("PASSED", "PENDING"))
        self.assertEqual(source, before)
        prompt = agent_instructions({"original_website": source})
        for required in ["Leite Formularaktionen nicht auf page_routes um", "nullbasierte Feldindizes", "omitted_field_changes"]:
            self.assertIn(required, prompt)
