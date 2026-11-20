from copy import deepcopy
from html import escape

from app.source_navigation_forms import original_navigation_forms
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourceNavigationFormCases(SourceCase):
    destination = "https://maps.example.invalid/maps?q=Stra%C3%9Fe+8&layer=one&layer=two&empty="
    form = (
        '<form action="https://maps.example.invalid/maps" method="get" target="_blank" rel="noopener noreferrer">'
        '<input type="hidden" name="q" value="Straße 8">'
        '<input type="hidden" name="layer" value="one">'
        '<input type="hidden" name="layer" value="two">'
        '<input type="hidden" name="empty" value="">'
        '<button type="submit">Anfahrt</button></form>'
    )

    def source(self):
        return {"pages": [source_page('<a href="' + escape(self.destination, quote=True) + '">Anfahrt</a>')]}

    def test_original_get_navigation_preserves_the_exact_ordered_query_and_remains_non_business_form(self):
        source = self.source()
        original = deepcopy(source)
        for form in [self.form, self.form.replace('method="get"', 'method="GET"'), self.form.replace('method="get"', "method")]:
            with self.subTest(form=form):
                self.assertEqual(original_navigation_forms(form, "index.html", {self.destination}), {0: self.destination})
                self.files({"index.html": viewport + form})
                result = check_source_preservation(self.workspace, source)
                self.assertEqual(result["original_links"], "PASSED")
                self.assertEqual(result["original_forms"], "PASSED")
                self.assertEqual(result["form_submission"], "NOT_REQUIRED")
        self.assertEqual(source, original)

    def test_changed_destination_or_query_cannot_be_accepted_as_original_navigation(self):
        changes = [
            ('method="get"', 'method="post"'),
            ("maps.example.invalid/maps", "foreign.example.invalid/maps"),
            ('value="one"', 'value="changed"'),
            ('<input type="hidden" name="empty" value="">', ""),
            ("</form>", '<input type="hidden" name="extra" value="yes"></form>'),
            ('value="one"', 'value="two"'),
            ('type="hidden"', 'type="text"'),
            ('<button type="submit">', '<button type="submit" name="extra" value="yes">'),
            ('<button type="submit">', '<button type="submit" formaction="https://foreign.example.invalid/">'),
        ]
        for before, after in changes:
            with self.subTest(change=(before, after)):
                changed = self.form.replace(before, after, 1)
                self.assertEqual(original_navigation_forms(changed, "index.html", {self.destination}), {})
                self.files({"index.html": viewport + changed})
                self.assertEqual(set(self.issue_codes(self.source())), {"original-link-missing", "unexpected-form"})

    def test_ambiguous_disabled_or_scripted_controls_remain_unexpected_forms(self):
        variants = [
            self.form.replace('type="submit"', 'type="submit" disabled'),
            self.form.replace('name="q"', 'name="q" name="different"'),
            self.form.replace("<form ", '<form onsubmit="return false" '),
            self.form.replace("</form>", '<button type="submit">Nochmals</button></form>'),
            self.form.replace("</form>", "<textarea></textarea></form>"),
            self.form.replace("</form>", "<select></select></form>"),
            self.form.replace("</form>", "<script></script></form>"),
            self.form.replace("</form>", "<template></template></form>"),
            self.form.replace("</form>", "<form></form></form>"),
            self.form.replace("</form>", ""),
            "<fieldset disabled>" + self.form + "</fieldset>",
            self.form + '<input form="own" name="extra">',
            '<base href="https://foreign.example.invalid/">' + self.form,
        ]
        for form in variants:
            with self.subTest(form=form):
                self.assertEqual(original_navigation_forms(form, "index.html", {self.destination}), {})

    def test_hidden_values_never_enter_the_public_original_form_contract(self):
        page = source_page(self.form)
        self.assertTrue(page["forms"][0]["requires_session"])
        self.assertEqual(len(page["forms"][0]["fields"]), 1)
        self.assertNotIn("Straße", str(page["forms"]))
        for address in [self.destination + "#own", self.destination.replace("https://", "https://user:secret@"), "https://[invalid"]:
            with self.subTest(address=address):
                self.assertEqual(original_navigation_forms(self.form, "index.html", {address}), {})
        changed = self.form.replace('name="q"', 'name="_charset_"')
        allowed = self.destination.replace("?q=", "?_charset_=")
        self.assertEqual(original_navigation_forms(changed, "index.html", {allowed}), {})

    def test_original_business_forms_still_need_their_own_matching_contract(self):
        business = '<form action="https://own-source.example.invalid/send" method="post"><input name="email" type="email"></form>'
        source = self.source()
        source["pages"][0] = source_page('<a href="' + escape(self.destination, quote=True) + '">Anfahrt</a>' + business)
        self.files({"index.html": viewport + self.form + business})
        self.assertEqual(original_navigation_forms(self.form + business, "index.html", {self.destination}), {0: self.destination})
        self.assertEqual(check_source_preservation(self.workspace, source)["form_submission"], "PENDING")
        self.files({"index.html": viewport + business + self.form})
        self.assertEqual(original_navigation_forms(business + self.form, "index.html", {self.destination}), {1: self.destination})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_forms"], "PASSED")
