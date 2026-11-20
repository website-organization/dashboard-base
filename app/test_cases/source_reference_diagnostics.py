from unittest import TestCase

from app.agent_files import AgentResponseError
from app.agent_protocol import parse_response


class SourceReferenceDiagnosticCases(TestCase):
    def parse(self, content):
        source = {"pages": [{"url": "https://own.example.invalid/", "text": ["Original & Text"], "compact_text_wrappers": True}]}
        return parse_response(
            {"files": [{"path": "index.html", "content": content}], "delete": []},
            "own-source",
            source=source,
            routes={source["pages"][0]["url"]: "index.html"},
        )

    def test_rejected_table_reference_identifies_actual_line_and_valid_local_correction_preserves_original(self):
        invalid = "<table>\n<tr>\n<td><strong>{{text:0:0}}</strong></td>\n</tr>\n</table>"
        with self.assertRaises(AgentResponseError) as failure:
            self.parse(invalid)
        self.assertEqual(failure.exception.path, "index.html")
        message = str(failure.exception)
        self.assertIn("Zeile 3", message)
        self.assertIn("<td><strong>{{text:0:0}}</strong></td>", message)
        self.assertIn("<span>{{text:0:0}}</span>", message)
        corrected = invalid.replace("<td><strong>{{text:0:0}}</strong></td>", "<td>\n<strong>{{text:0:0}}</strong>\n</td>")
        parsed = self.parse(corrected)
        self.assertIn("<strong>Original &amp; Text</strong>", parsed["files"][0]["content"])
        self.assertNotIn("{{text:", parsed["files"][0]["content"])

    def test_malformed_large_line_has_bounded_feedback_and_never_becomes_accepted_markup(self):
        for prefix in ["x" * 4000, "<script>", '<span aria-hidden="true">']:
            with self.subTest(prefix=prefix[:40]), self.assertRaises(AgentResponseError) as failure:
                self.parse(prefix + "{{text:0:0}}")
            self.assertLess(len(str(failure.exception)), 500)
            self.assertIn("Zeile 1", str(failure.exception))
