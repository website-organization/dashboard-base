import unittest
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_prompt_snapshot import prompt_snapshot
from app.agent_workspace import AgentWorkspace
from app.generation_batches import generate_batches
from app.generation_forms import check_generation_forms, source_navigation_form_hints
from app.source_document import SourceDocument
from app.source_generation_instructions import source_generation_instructions
from app.website_snapshot import saved_response
from app.website_validation import SiteValidationError


class GenerationNavigationFormCases(unittest.TestCase):
    def setUp(self):
        self.url = "https://maps.example.invalid/maps?q=Stra%C3%9Fe+8&literal=%2B&layer=one&layer=two&empty="
        self.page = {"links": [{"url": self.url, "text": "Anfahrt"}], "forms": []}
        self.source = {"pages": [self.page]}
        self.hint = source_navigation_form_hints(self.page)[0]
        self.form = '<form action="' + self.hint["action"] + '" method="get">'
        for field in self.hint["ordered_hidden_fields"]:
            self.form += '<input type="hidden" name="' + escape(field["name"], quote=True) + '" value="'
            self.form += escape(field["value"], quote=True) + '">'
        self.form += '<button type="submit">Anfahrt</button></form>'

    def response(self, content):
        return {"files": [{"path": "pages/own.html", "content": content}], "delete": [], "media": []}

    def test_exact_decoded_ordered_fields_keep_spaces_literal_plus_duplicates_and_empty_values(self):
        self.assertEqual(
            self.hint["ordered_hidden_fields"],
            [
                {"name": "q", "value": "Straße 8"},
                {"name": "literal", "value": "+"},
                {"name": "layer", "value": "one"},
                {"name": "layer", "value": "two"},
                {"name": "empty", "value": ""},
            ],
        )
        check_generation_forms(self.response(self.form), self.source)
        instructions = source_generation_instructions({"original_website": {"pages": [{"navigation_form_hints": [self.hint]}]}})
        self.assertIn("decodierten Werten", instructions)
        self.assertEqual(source_navigation_form_hints({"links": [{"url": "mailto:own@example.invalid", "text": "Mail"}]}), [])

    def test_navigation_query_changes_fail_in_the_current_batch_without_weakening_business_form_validation(self):
        for content in [
            self.form.replace("Straße 8", "Straße+8"),
            self.form.replace('value="+"', 'value=" "'),
            self.form.replace('value="one"', 'value="two"'),
            self.form.replace('method="get"', 'method="post"'),
        ]:
            with self.subTest(content=content), self.assertRaises(SiteValidationError) as failure:
                check_generation_forms(self.response(content), self.source)
            self.assertEqual(failure.exception.feedback["issues"][0], {"path": "pages/own.html", "code": "unexpected-form", "form_index": 0})
        business = '<form action="https://own.example.invalid/contact" method="post"><input name="message" required></form>'
        parser = SourceDocument("https://own.example.invalid/")
        parser.feed(business)
        parser.close()
        source = {"pages": [{**self.page, "forms": parser.document()["forms"]}]}
        check_generation_forms(self.response(business), source)
        with self.assertRaises(SiteValidationError):
            check_generation_forms(self.response(business.replace(" required", "")), source)
        check_generation_forms(self.response("<p>Existing content</p>"), source)

    def test_current_panorama_information_is_visible_to_generation_and_repairs_without_unrelated_html(self):
        entries = [
            {"path": path, "content": content, "sha256": str(index)}
            for index, (path, content) in enumerate(
                [
                    ("index.html", "Own index"),
                    ("pages/page-2.html", "Own page"),
                    ("source-tour/information.html", self.form),
                    ("source-other/information.html", "Unrelated prepared information"),
                    ("pages/page-3.html", "Other page"),
                ]
            )
        ]
        workspace = SimpleNamespace(snapshot=lambda: entries)
        bindings = [
            {"page": "pages/page-2.html", "path": "source-tour/information.html"},
            {"page": "pages/page-3.html", "path": "source-other/information.html"},
        ]
        for brief in [
            {"generation_batch": {"paths": ["pages/page-2.html"], "start": 1}},
            {"validation_feedback": {"issues": [{"path": "pages/page-2.html", "code": "unexpected-form"}]}},
        ]:
            snapshot = {entry["path"]: entry for entry in prompt_snapshot(workspace, {**brief, "panorama_bindings": bindings})}
            self.assertEqual(snapshot["source-tour/information.html"]["content"], self.form)
            self.assertNotIn("content", snapshot["source-other/information.html"])
            self.assertNotIn("content", snapshot["pages/page-3.html"])

    def test_batch_preflight_uses_the_approved_transferred_form_contract_instead_of_the_frozen_server_action(self):
        html = '<form action="https://website.invalid/__forms/42/own" method="post"><input name="message" required></form>'
        parser = SourceDocument("https://own.example.invalid/")
        parser.feed(html)
        parser.close()
        transferred = {"pages": [parser.document()]}
        original = {
            "pages": [
                {**transferred["pages"][0], "forms": [{**transferred["pages"][0]["forms"][0], "action": "https://own.example.invalid/old.asp"}]}
            ]
        }
        state = {"source": original, "base_names": [], "generation_strategy": "SOURCE_REFERENCES", "generation_next_page": 0}
        progress = SimpleNamespace(
            brief={"slug": "own-source"}, state=state, verify=lambda: None, save=lambda stage, **values: state.update(stage=stage, **values)
        )
        response = {"files": [{"path": "index.html", "content": html}], "delete": [], "media": []}
        with (
            TemporaryDirectory() as directory,
            patch("app.generation_batches.transferred_source", return_value=transferred),
            patch("app.generation_batches.requested_changes", return_value=response),
        ):
            workspace = AgentWorkspace(Path(directory), "own-source")
            generate_batches(progress, workspace, saved_response)
        self.assertEqual(state["generation_next_page"], 1)
        self.assertEqual(original["pages"][0]["forms"][0]["action"], "https://own.example.invalid/old.asp")
