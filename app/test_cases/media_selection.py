import unittest

from app.media_css import css_addresses, css_resources
from app.media_document import MediaDocument
from app.media_srcset import srcset_addresses, valid_descriptors


class MediaSelectionCases(unittest.TestCase):
    def test_media_visibility_preserves_hidden_flags_without_hiding_other_visible_uses(self):
        parser = MediaDocument("https://own.example.invalid/")
        parser.feed('<div hidden><img src="shared.png"><img src="flag.png"></div><img src="shared.png">')
        parser.feed('<img style="display:none" src="other-flag.png"><img src="visible.png">')
        parser.close()
        entries = {entry["url"].rsplit("/", 1)[-1]: entry for entry in parser.media()}
        self.assertNotIn("initially_hidden", entries["shared.png"])
        self.assertNotIn("initially_hidden", entries["visible.png"])
        self.assertTrue(entries["flag.png"]["initially_hidden"])
        self.assertTrue(entries["other-flag.png"]["initially_hidden"])

    def test_srcset_keeps_only_valid_density_width_and_height_candidates(self):
        for descriptors, expected in [
            ([], True),
            (["1w"], True),
            (["1w", "2h"], True),
            (["0w"], False),
            (["0h"], False),
            (["2h"], False),
            (["0x"], True),
            ([".5x"], True),
            (["1e2x"], True),
            (["-1x"], False),
            (["1e999x"], False),
            (["1w", "2w"], False),
            (["1x", "2x"], False),
            (["1w", "1x"], False),
            (["1h", "1h", "1w"], False),
            (["bad"], False),
        ]:
            with self.subTest(descriptors=descriptors):
                self.assertEqual(valid_descriptors(descriptors), expected)
        value = " , own.png 1x, retina.png 2x, bad.png -1x, wide.png 400w 200h, broken.png calc(1, 2), plain.png, "
        self.assertEqual(srcset_addresses(value), ["own.png", "retina.png", "wide.png", "plain.png"])
        self.assertEqual(srcset_addresses("data:image/png;base64,own 1x, normal.png 2x"), ["data:image/png;base64,own", "normal.png"])

    def test_css_resources_distinguish_imports_nested_urls_and_image_sets(self):
        content = '@import "own.css"; @import url("nested.css"); a{background:image-set("one.png" 1x,url(two.png) 2x)}'
        self.assertEqual(css_resources(content), [("own.css", "stylesheet"), ("nested.css", "stylesheet"), ("one.png", "css"), ("two.png", "css")])
        self.assertEqual(css_addresses('a{filter:url(#own);b:var(--own,url("fallback.png"))}'), ["#own", "fallback.png"])
        for invalid in ['a{b:url("a" "b")}', 'a{b:url(bad"quoted)}', '@import "own.css";']:
            with self.subTest(css=invalid), self.assertRaises(ValueError):
                css_addresses(invalid)

    def test_media_document_preserves_lazy_responsive_video_svg_and_stylesheet_references(self):
        parser = MediaDocument("https://own.example.invalid/path/")
        parser.feed(
            '<base href="https://own.example.invalid/assets/"><base href="https://foreign.example.invalid/">'
            '<img data-src="own.png" srcset="own.png 1x, retina.png 2x" alt="Own">'
            '<video src="own.mp4" poster="poster.png"></video><object data="own.svg"></object>'
            '<svg><image href="inside.png"/><use xlink:href="#shape"/></svg>'
            '<link rel="stylesheet" href="own.css"><link rel="preload" as="font" href="own.woff2">'
            '<style>a{background:url(style.png)}</style><div style="background:url(inline.png)"></div>'
            '<img src="https://user:pw@example.invalid/a.png"><img src="https://own.example.invalid:444/a.png">'
        )
        parser.close()
        entries = parser.media()
        self.assertTrue(parser.has_base)
        self.assertEqual(len(entries), 11)
        self.assertTrue(all(entry["url"].startswith("https://own.example.invalid/assets/") for entry in entries))
        self.assertEqual(entries[0], {"url": "https://own.example.invalid/assets/own.png", "kind": "img", "alt": "Own"})
        self.assertEqual({entry["kind"] for entry in entries}, {"img", "video", "poster", "object", "image", "use", "stylesheet", "link", "css"})
