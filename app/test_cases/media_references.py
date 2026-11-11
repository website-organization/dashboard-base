from app.media_references import check_media_references
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_validation import SiteValidationError


class MediaReferenceCases(WorkspaceCase):
    def issues(self):
        with self.assertRaises(SiteValidationError) as raised:
            check_media_references(self.workspace)
        self.assertEqual(raised.exception.feedback["step"], "media-references")
        return raised.exception.feedback["issues"]

    def test_local_media_validation_resolves_html_css_svg_and_encoded_paths_without_mutation(self):
        self.write("media/own.png", b"Own opaque media fixture")
        self.write("media/own.woff2", b"Own opaque font fixture")
        self.write("index.html", b'<img src="media/%6fwn.png"><style>a{background:url(media/%6fwn.png)}</style>')
        self.write("styles/own.css", b"a{src:url(../media/own.woff2)}")
        self.write("own.svg", b'<svg><use href="#own"/><image href="media/%6fwn.png"/></svg>')
        original = self.workspace.files()
        self.assertEqual(check_media_references(self.workspace), {"static_media_references": "PASSED"})
        self.assertEqual(self.workspace.files(), original)

    def test_local_media_validation_rejects_remote_data_absolute_host_controls_and_missing_files(self):
        for address, expected in [
            ("https://foreign.example.invalid/a.png", "media-must-be-local"),
            ("//foreign.example.invalid/a.png", "media-must-be-local"),
            ("https://website.invalid/a.png", "media-must-be-local"),
            ("data:image/png;base64,own", "media-must-be-local"),
            ("media\\own.png", "media-must-be-local"),
            ("own\x01.png", "media-must-be-local"),
            ("https://[broken/", "media-must-be-local"),
            ("missing.png", "local-media-missing"),
            ("%2e%2e/outside.png", "local-media-missing"),
        ]:
            self.write("index.html", f'<img src="{address}">'.encode())
            with self.subTest(address=address):
                self.assertEqual(self.issues()[0]["code"], expected)
        self.write("index.html", b'<base href="/"><img src="#own">')
        self.assertEqual(self.issues()[0]["code"], "media-base-not-local")

    def test_unreadable_media_css_is_explicit_and_feedback_is_bounded(self):
        for name, content in [("index.html", b'<style>a{b:url("a" "b")}</style>'), ("style.css", b'a{b:url("a" "b")}')]:
            self.write("index.html", b"Own index")
            self.write(name, content)
            with self.subTest(path=name):
                self.assertIn("media-css-unreadable", [issue["code"] for issue in self.issues()])
            (self.workspace.site / name).unlink()
        self.write("index.html", b'<img src="https://foreign.example.invalid/a.png">' * 31)
        self.assertEqual(len(self.issues()), 30)
