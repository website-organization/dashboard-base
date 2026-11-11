import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_workspace import AgentWorkspace
from app.source_document import SourceDocument
from app.source_preservation import check_source_preservation
from app.website_validation import SiteValidationError

viewport = '<meta name="viewport" content="width=device-width, initial-scale=1">'


def source_page(content, url="https://own-source.example.invalid/"):
    parser = SourceDocument(url)
    parser.feed(content)
    parser.close()
    return parser.document()


class SourceCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-source-check-")
        self.addCleanup(temporary.cleanup)
        self.workspace = AgentWorkspace(temporary.name, "own-source")

    def files(self, entries):
        for path in self.workspace.site.rglob("*"):
            if path.is_file():
                path.unlink()
        for name, content in entries.items():
            destination = self.workspace.site / Path(name)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(content, encoding="utf-8")

    def issue_codes(self, source):
        with self.assertRaises(SiteValidationError) as failure:
            check_source_preservation(self.workspace, source)
        self.assertEqual(failure.exception.feedback["step"], "content")
        return [issue["code"] for issue in failure.exception.feedback["issues"]]
