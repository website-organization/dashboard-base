from copy import deepcopy
from unittest import TestCase

from app.agent_files import AgentFileError, AgentFileLimitError
from app.agent_protocol import parse_response, response_schema


class AgentTemplateCases(TestCase):
    def response(self):
        return {
            "pages": {"index.html": ["{{include:header}}", "<h1>Eigene Startseite</h1>", "{{include:footer}}"]},
            "files": [{"path": "assets/site.css", "lines": ["body { color: blue; }"]}],
            "media": [],
            "delete": [],
            "templates": [
                {"name": "header", "lines": ['<!doctype html><html lang="de"><head><title>Eigene Seite</title></head><body>']},
                {"name": "footer", "lines": ["<footer>Eigener Kontakt</footer></body></html>"]},
            ],
        }

    def test_shared_html_templates_expand_losslessly_before_normal_scope_checks(self):
        response = self.response()
        original = deepcopy(response)
        parsed = parse_response(response, "own-site", pages=["index.html"])
        expected = "\n".join([response["templates"][0]["lines"][0], "<h1>Eigene Startseite</h1>", response["templates"][1]["lines"][0]]) + "\n"
        self.assertEqual(parsed["files"][0], {"path": "index.html", "content": expected})
        self.assertEqual(parsed["files"][1], {"path": "assets/site.css", "content": "body { color: blue; }\n"})
        self.assertNotIn("templates", parsed)
        self.assertEqual(response, original)
        self.assertIn("templates", response_schema(pages=["index.html"])["required"])
        self.assertNotIn("templates", response_schema()["properties"])

    def test_templates_cannot_nest_escape_scope_leave_unknown_markers_or_overflow_expanded_files(self):
        candidates = []
        for entries in [
            None,
            [{"name": "header", "lines": ["{{include:footer}}"]}],
            [{"name": "header", "lines": []}],
            [{"name": "../header", "lines": ["Own content"]}],
            [{"name": "header", "lines": ["a" * 151]}],
            [{"name": "header", "lines": ["Own"]}, {"name": "header", "lines": ["Other"]}],
            [{"name": "header", "lines": ["Own"]}] * 13,
        ]:
            candidates.append({**self.response(), "templates": entries})
        candidates.append({**self.response(), "pages": {"index.html": ["prefix {{include:header}}"]}})
        candidates.append({**self.response(), "templates": [{"name": "header", "lines": ["Own"] * 150}, self.response()["templates"][1]]})
        candidates.append({**self.response(), "files": [{"path": "../other.css", "lines": ["Own"]}]})
        for response in candidates:
            with self.subTest(response=response), self.assertRaises(AgentFileError):
                parse_response(response, "own-site", pages=["index.html"])
        response = self.response()
        response["templates"][0]["lines"] = ["Own"] * 150
        with self.assertRaises(AgentFileLimitError) as failure:
            parse_response(response, "own-site", pages=["index.html"])
        self.assertEqual(failure.exception.path, "index.html")
        self.assertEqual(failure.exception.actual["lines"], 152)
        self.assertEqual(failure.exception.actual["longest_line"], len(response["templates"][1]["lines"][0]))
