from io import BytesIO

from PIL import Image

from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourceMediaLinkCases(SourceCase):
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
