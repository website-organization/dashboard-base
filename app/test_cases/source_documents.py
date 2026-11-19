from copy import deepcopy

from app.source_document import SourceDocument
from app.source_preservation import SourceFunctionUnavailable, check_source_functions, form_signature
from app.test_cases.source_fixtures import SourceCase, source_page


class SourceDocumentCases(SourceCase):
    def test_document_keeps_declared_language_without_guessing_missing_or_invalid_tags(self):
        for language in ["de", "en-GB", "ru", "es", "fr-CA", "zh-Hant-TW"]:
            with self.subTest(language=language):
                self.assertEqual(source_page(f'<html lang="{language}"><p>Own text</p></html>')["language"], language)
        for language in ["", "de_DE", "not a language", "a" * 65]:
            with self.subTest(language=language):
                self.assertNotIn("language", source_page(f'<html lang="{language}"><p>Own text</p></html>'))
        self.assertNotIn("language", source_page("<p>Own text</p>"))
        self.assertEqual(source_page('<html xml:lang="en"><p>Own text</p></html>')["language"], "en")
        for language in ["gb", "GB"]:
            self.assertEqual(source_page(f'<html lang="{language}"><p>Own text</p></html>')["language"], "en")
        evidence = '<meta name="nextshopcms-language" content="ru"><a class="lang_act" href="/ru">Original language</a>'
        actual = source_page('<html lang="gb">' + evidence + "</html>")
        self.assertEqual((actual["language"], actual["declared_language"]), ("ru", "en"))
        self.assertEqual(actual["language_evidence"]["method"], "CMS_AND_ACTIVE_LANGUAGE_LINK")
        for active in ["/de", "https://foreign.example.invalid/ru"]:
            with self.subTest(active=active), self.assertRaises(ValueError):
                source_page('<html lang="gb">' + evidence.replace('href="/ru"', 'href="' + active + '"') + "</html>")

    def test_document_addresses_reject_credentials_controls_ports_and_oversize(self):
        parser = SourceDocument("https://own-source.example.invalid/path/")
        for value, expected in [
            ("../contact#own", "https://own-source.example.invalid/contact#own"),
            ("mailto:own@example.invalid", "mailto:own@example.invalid"),
            ("tel:+491234", "tel:+491234"),
            ("", "https://own-source.example.invalid/path/"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(parser.address(value), expected)
        for value in [
            "javascript:alert(1)",
            "file:///tmp/own",
            "https://user:password@example.invalid/",
            "https://example.invalid:0/",
            "https://example.invalid:65536/",
            "https://[broken/",
            "https://example.invalid/\npath",
            "https://example.invalid/\x7fpath",
        ]:
            with self.subTest(value=value):
                self.assertIsNone(parser.address(value))
        for length in [4095, 4096, 4097]:
            value = "https://own-source.example.invalid/"
            value += "a" * (length - len(value))
            with self.subTest(length=length):
                self.assertEqual(parser.address(value), value if length <= 4096 else None)

    def test_document_first_safe_base_and_named_anchors_are_preserved(self):
        document = source_page(
            '<base href="javascript:bad"><base href="https://own-base.example.invalid/first/">'
            '<base href="https://foreign.example.invalid/"><title>Eigener Titel</title>'
            '<a name="legacy" id="own" href="contact" aria-label="Kontakt">Details</a>'
            '<meta name="VIEWPORT" content=" WIDTH = DEVICE-WIDTH, initial-scale=1">'
        )
        self.assertEqual(document["title"], "Eigener Titel")
        self.assertEqual(document["anchors"], ["legacy", "own"])
        self.assertEqual(document["links"], [{"url": "https://own-base.example.invalid/first/contact", "text": "Kontakt Details", "absolute": False}])
        self.assertTrue(document["viewport"])
        self.assertEqual(document["text"], ["Details"])

    def test_actual_forms_keep_external_owners_selects_textarea_and_constraints(self):
        document = source_page(
            '<input form="own-form" name="outside" value="own">'
            '<form id="own-form" method="POST" enctype="multipart/form-data" action="/send">'
            '<textarea name="message" minlength="2" maxlength="20">Eigene\nNachricht</textarea>'
            '<select name="choice" multiple><option selected>Erste Wahl</option>'
            '<option value="second" disabled>Zweite</option></select>'
            '<input name="count" type="number" min="1" max="8" step="1" disabled>'
            '<input name="pattern" pattern="[a-z]+" size="12"><input name="file" type="file" accept="image/png">'
            '<button name="send">Senden</button></form>'
        )
        self.assertEqual(len(document["forms"]), 1)
        form = document["forms"][0]
        self.assertEqual(
            (form["action"], form["method"], form["enctype"]), ("https://own-source.example.invalid/send", "post", "multipart/form-data")
        )
        fields = {field["name"]: field for field in form["fields"]}
        self.assertEqual(len(fields), 7)
        self.assertEqual(fields["outside"]["value"], "own")
        self.assertEqual(fields["message"]["value"], "Eigene\nNachricht")
        self.assertEqual((fields["message"]["minlength"], fields["message"]["maxlength"]), ("2", "20"))
        self.assertEqual(
            fields["choice"]["options"],
            [
                {"value": "Erste Wahl", "selected": True, "disabled": False, "label": "Erste Wahl"},
                {"value": "second", "selected": False, "disabled": True, "label": "Zweite"},
            ],
        )
        self.assertTrue(fields["choice"]["multiple"])
        self.assertTrue(fields["count"]["disabled"])
        self.assertEqual([fields["count"][key] for key in ["min", "max", "step"]], ["1", "8", "1"])
        self.assertEqual(fields["pattern"]["pattern"], "[a-z]+")
        self.assertEqual(fields["file"]["accept"], "image/png")
        self.assertEqual(fields["send"]["type"], "submit")
        check_source_functions({"pages": [document]})

    def test_session_bound_or_unsupported_forms_require_separate_function_transfer(self):
        for element in ['<input type="hidden" name="token">', '<input type="password" name="password">']:
            with self.subTest(element=element), self.assertRaises(SourceFunctionUnavailable):
                check_source_functions({"pages": [source_page("<form>" + element + "</form>")]})
        base = source_page('<form action="/send" method="post"><input name="own"></form>')
        for changes in [{"action": None}, {"action": ""}, {"action": "file:///tmp/own"}, {"method": "dialog"}, {"requires_session": True}]:
            page = deepcopy(base)
            page["forms"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(SourceFunctionUnavailable):
                check_source_functions({"pages": [page]})
        for action in ["https://own-source.example.invalid/send", "http://own-source.example.invalid/send", "mailto:own@example.invalid"]:
            for method in ["get", "post"]:
                page = deepcopy(base)
                page["forms"][0].update(action=action, method=method)
                with self.subTest(action=action, method=method):
                    check_source_functions({"pages": [page]})
        check_source_functions({"pages": [source_page("<p>Ohne Formular</p>")]})

    def test_form_signature_binds_all_transfer_fields_without_mutating_input(self):
        form = source_page('<form action="/send"><input name="own" required></form>')["forms"][0]
        original = deepcopy(form)
        signature = form_signature(form)
        for key, value in [
            ("action", "https://other.example.invalid/send"),
            ("method", "post"),
            ("enctype", "multipart/form-data"),
            ("fields", []),
            ("requires_session", True),
        ]:
            with self.subTest(field=key):
                self.assertNotEqual(form_signature({**form, key: value}), signature)
        minimal = {key: value for key, value in form.items() if key not in {"enctype", "requires_session"}}
        self.assertEqual(form_signature(minimal), signature)
        self.assertEqual(form, original)
