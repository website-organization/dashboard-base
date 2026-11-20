import hashlib
from io import BytesIO

from PIL import Image

from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport
from app.website_validation import SiteValidationError


class SourceMediaLinkCases(SourceCase):
    def test_original_resource_links_accept_only_their_verified_local_image_or_pdf_bytes(self):
        for suffix, content in [("png", self.image), ("pdf", b"%PDF-1.4\nOwn original document\n%%EOF")]:
            with self.subTest(suffix=suffix):
                url = "https://own-source.example.invalid/original." + suffix
                path = "assets/own." + suffix
                source = {"pages": [source_page('<p>Own content</p><a href="' + url + '">Original</a>')]}
                self.files({"index.html": viewport + '<p>Own content</p><a href="' + path + '">Original</a>'})
                self.workspace.receive_media({path: content})
                binding = {"path": path, "url": url, "sha256": hashlib.sha256(content).hexdigest()}
                self.assertEqual(check_source_preservation(self.workspace, source, [binding])["original_links"], "PASSED")
                for invalid in [[], [{**binding, "sha256": "0" * 64}], [{**binding, "url": url + "?other"}], [{**binding, "path": "../own.pdf"}]]:
                    with self.subTest(binding=invalid), self.assertRaises(SiteValidationError) as failure:
                        check_source_preservation(self.workspace, source, invalid)
                    self.assertIn("original-link-missing", [item["code"] for item in failure.exception.feedback["issues"]])
                    issue = next(item for item in failure.exception.feedback["issues"] if item["code"] == "original-link-missing")
                    self.assertEqual((issue["original_url"], issue["expected_url"], issue["label"]), (url, url, "Original"))
                self.workspace.receive_media({path: content + b"changed"})
                with self.assertRaises(SiteValidationError):
                    check_source_preservation(self.workspace, source, [binding])

    def setUp(self):
        super().setUp()
        output = BytesIO()
        Image.new("RGB", (2, 2), (30, 80, 120)).save(output, format="PNG")
        self.image = output.getvalue()
        self.original = '<p>Own content</p><a href="https://own-source.example.invalid/image.png">Original</a>'
        self.source = {"pages": [source_page(self.original)]}

    def test_existing_local_image_and_text_download_links_are_valid_without_changing_original_targets(self):
        self.files(
            {
                "index.html": viewport + self.original + '<a href="assets/own.png">Zoom</a><a href="assets/own.txt">Download</a>',
                "assets/own.txt": "Own original download",
            }
        )
        self.workspace.receive_media({"assets/own.png": self.image})
        self.assertEqual(check_source_preservation(self.workspace, self.source)["original_links"], "PASSED")

    def test_missing_empty_assets_and_unknown_fragments_still_fail_original_link_validation(self):
        for target in ["assets/missing.png", "assets/empty.txt", "assets/own.png#missing", "missing.html", "#missing"]:
            with self.subTest(target=target):
                self.files({"index.html": viewport + self.original + '<a href="' + target + '">Additional</a>', "assets/empty.txt": ""})
                self.workspace.receive_media({"assets/own.png": self.image})
                self.assertIn("local-link-broken", self.issue_codes(self.source))
