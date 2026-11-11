import gzip
import unittest
from xml.etree.ElementTree import ParseError, fromstring

from defusedxml.common import DefusedXmlException

from app.media_svg import svg_content


class MediaSvgCases(unittest.TestCase):
    def test_svg_static_links_and_local_paints_remain_deterministic(self):
        content = (
            b'<svg xmlns="http://www.w3.org/2000/svg"><defs><path id="own"/></defs>'
            b'<use href="#own" fill="url(#own)"/><a href="https://own.example.invalid/"><text>Own</text></a>'
            b"<style>.own{fill:url(#own)}</style></svg>"
        )
        first = svg_content(content)
        self.assertEqual(first, svg_content(content))
        root = fromstring(gzip.decompress(first))
        self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg")
        self.assertEqual(len(root), 4)
        self.assertIn(b"https://own.example.invalid/", gzip.decompress(first))

    def test_svg_rejects_active_elements_events_external_resources_base_and_processing_instructions(self):
        for content in [
            "<script>own()</script>",
            "<foreignObject/>",
            "<iframe/>",
            "<object/>",
            "<embed/>",
            "<animate/>",
            "<animateMotion/>",
            "<animateTransform/>",
            "<set/>",
            "<discard/>",
            '<g onclick="own()"/>',
            '<image href="https://foreign.example.invalid/a.png"/>',
            '<use href="foreign.svg#own"/>',
            '<a href="javascript:own()"/>',
            '<g xml:base="https://foreign.example.invalid/"/>',
            '<path style="fill:url(https://foreign.example.invalid/a.svg)"/>',
            '<style>@import "foreign.css";</style>',
            "<?own data?>",
        ]:
            with self.subTest(svg=content), self.assertRaises(ValueError):
                svg_content(("<svg>" + content + "</svg>").encode())
        for content in [b"<html/>", b"<svg>", b'<!DOCTYPE svg [<!ENTITY own "unsafe">]><svg>&own;</svg>']:
            with self.subTest(source=content), self.assertRaises((ValueError, ParseError, DefusedXmlException)):
                svg_content(content)

    def test_svg_raw_size_node_count_and_nesting_depth_have_exact_limits(self):
        for size in [2 * 1024 * 1024 - 1, 2 * 1024 * 1024, 2 * 1024 * 1024 + 1]:
            content = b"<svg>" + b" " * (size - 11) + b"</svg>"
            with self.subTest(bytes=size):
                if size > 2 * 1024 * 1024:
                    with self.assertRaises(ValueError):
                        svg_content(content)
                else:
                    self.assertEqual(fromstring(gzip.decompress(svg_content(content))).tag, "svg")
        for count in [9999, 10000, 10001]:
            content = b"<svg>" + b"<g/>" * (count - 1) + b"</svg>"
            with self.subTest(nodes=count):
                if count > 10000:
                    with self.assertRaises(ValueError):
                        svg_content(content)
                else:
                    self.assertEqual(len(fromstring(gzip.decompress(svg_content(content)))), count - 1)
        for depth in [63, 64, 65]:
            content = b"<svg>" + b"<g>" * depth + b"</g>" * depth + b"</svg>"
            with self.subTest(depth=depth):
                if depth > 64:
                    with self.assertRaises(ValueError):
                        svg_content(content)
                else:
                    self.assertTrue(svg_content(content).startswith(b"\x1f\x8b"))
