from unittest import TestCase

from app.static_text_targets import static_text_targets


class StaticTextTargetCases(TestCase):
    def targets(self, content):
        return static_text_targets([{"path": "index.html", "content": content}])["pages"][0]["targets"]

    def test_static_text_references_count_actual_siblings_without_inventing_a_missing_seventh_paragraph(self):
        values = ["Dr. med. M.A. Vollmer", "Mo.-Fr.", "9.00 - 12.00 Uhr", "Mo. Di. Do.", "14.00 - 17.00 Uhr", "nach Vereinbarung"]
        content = '<aside id="right"><h2>Sprechstundenzeiten:</h2>' + "".join("<p>" + value + "</p>" for value in values) + "</aside>"
        result = self.targets(content)
        self.assertIn({"selector": "#right > p:nth-of-type(6)", "text": "nach Vereinbarung"}, result)
        self.assertFalse(any("p:nth-of-type(7)" in entry["selector"] for entry in result))
        self.assertEqual(content.count("<p>"), 6)

    def test_static_text_references_preserve_inline_text_and_skip_hidden_scripts_implicit_table_paths_and_unbounded_hints(self):
        content = '<main id="own"><p>nach<span> Vereinbarung</span></p><p>A<br>B</p>'
        content += "<div hidden><p>Secret</p></div><script>fake();</script><table><tr><td><p>Cell</p></td></tr></table>"
        content += "<p>" + "x" * 201 + "</p><p>Safe &amp; readable</p></main>"
        result = self.targets(content)
        self.assertIn({"selector": "#own > p:nth-of-type(1)", "text": "nach Vereinbarung"}, result)
        self.assertIn({"selector": "#own > p:nth-of-type(2)", "text": "A B"}, result)
        self.assertIn({"selector": "#own > p:nth-of-type(4)", "text": "Safe & readable"}, result)
        self.assertFalse(any(entry["text"] in {"Secret", "Cell"} or len(entry["text"]) > 200 for entry in result))
        report = static_text_targets([{"path": "main.ts", "content": "ignored"}, {"path": "index.html", "content": '<p id="own">Valid</p>'}])
        self.assertIn("Unexecuted", report["scope"])
        self.assertEqual(len(report["pages"]), 1)
