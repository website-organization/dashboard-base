import unittest

from app.source_behavior import SourceBehavior


class SourceBehaviorCases(unittest.TestCase):
    def parse(self, content):
        parser = SourceBehavior("https://own.example.invalid/base/")
        parser.feed(content)
        parser.close()
        return parser

    def test_behavior_retains_parent_controls_inline_handlers_and_visible_text_without_passwords(self):
        parser = self.parse(
            '<form id="own"><section><label for="choice">Eigene <b>Wahl</b></label>'
            '<input type="password" value="secret"><input type="hidden" value="secret">'
            '<input name="choice" required data-mode="own" onclick="own()"></section></form>'
        )
        form, label, control = parser.elements
        self.assertEqual(form["tag"], "form")
        self.assertEqual((label["text"], label["parent"]), ("Eigene Wahl", 0))
        self.assertEqual((control["parent"], control["attributes"]["data-mode"]), (0, "own"))
        self.assertEqual(control["attributes"]["onclick"], "own()")
        self.assertNotIn("secret", str(parser.elements))

    def test_behavior_ignored_subtrees_and_script_types_do_not_pollute_controls(self):
        parser = self.parse(
            '<template><div><input name="ignored"></div></template><style>body{}</style>'
            '<script type="application/ld+json">{"own":true}</script>'
            '<script type="module">own()</script><button>Send</button>'
        )
        self.assertEqual(parser.scripts, [{"url": None, "text": "own()"}])
        self.assertEqual([element["tag"] for element in parser.elements], ["button"])
        self.assertEqual(parser.elements[0]["text"], "Send")

    def test_behavior_script_and_module_preload_share_the_same_exact_count_limit(self):
        for count in [31, 32, 33]:
            for kind in ["script", "preload", "mixed", "uppercase"]:
                entries = [
                    f'<link rel="modulepreload" href="{index}.js">'
                    if kind in {"preload", "uppercase"} or kind == "mixed" and index % 2
                    else f'<script src="{index}.js"></script>'
                    for index in range(count)
                ]
                if kind == "uppercase":
                    entries = [entry.replace("modulepreload", "MODULEPRELOAD") for entry in entries]
                with self.subTest(count=count, kind=kind):
                    if count > 32:
                        with self.assertRaises(ValueError):
                            self.parse("".join(entries))
                    else:
                        self.assertEqual(len(self.parse("".join(entries)).scripts), count)

    def test_behavior_control_attributes_inline_bytes_and_text_have_independent_exact_limits(self):
        for count in [511, 512, 513]:
            with self.subTest(controls=count):
                if count > 512:
                    with self.assertRaises(ValueError):
                        self.parse('<input name="own">' * count)
                else:
                    self.assertEqual(len(self.parse('<input name="own">' * count).elements), count)
        for size in [8191, 8192, 8193]:
            with self.subTest(attributes=size):
                if size > 8192:
                    with self.assertRaises(ValueError):
                        self.parse('<button id="' + "x" * size + '">own</button>')
                else:
                    self.assertEqual(len(self.parse('<button id="' + "x" * size + '">own</button>').elements), 1)
        for size in [256 * 1024 - 1, 256 * 1024, 256 * 1024 + 1]:
            with self.subTest(inline_bytes=size):
                if size > 256 * 1024:
                    with self.assertRaises(ValueError):
                        self.parse("<script>" + "x" * size + "</script>")
                else:
                    self.assertEqual(len(self.parse("<script>" + "x" * size + "</script>").scripts[0]["text"]), size)
        self.assertEqual(len(self.parse("<button>" + "x" * 2049 + "</button>").elements[0]["text"]), 2048)
