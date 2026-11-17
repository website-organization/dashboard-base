from app.agent_files import AgentFileError
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_limits import maximum_website_files


class WorkspaceChangeCases(WorkspaceCase):
    def test_workspace_invalid_replacements_and_deletions_fail_before_any_write(self):
        self.write("keep.txt", b"Own retained")
        for response in [
            self.change({"index.html": "Own new"}, ["absent.txt"]),
            self.change({"index.html": "Own new", "../foreign.txt": "Own escape"}),
            self.change({"index.html": "Own new", "bad.css": "x" * 151}),
            self.change({"index.html": ""}),
            self.change({"index.html": "Own new"}, ["index.html"]),
            self.change({"parent.txt": "Own file", "parent.txt/child.css": "Own nested"}),
        ]:
            before = self.workspace.files()
            with self.subTest(response=response), self.assertRaises(AgentFileError):
                self.workspace.apply(response)
            self.assertEqual(self.workspace.files(), before)

    def test_workspace_directory_replacement_is_rejected_even_when_nested_file_is_deleted(self):
        self.write("directory.txt/child.css", b"Own child")
        before = self.workspace.files()
        with self.assertRaises(AgentFileError):
            self.workspace.apply(self.change({"directory.txt": "Own replacement"}, ["directory.txt/child.css"]))
        self.assertEqual(self.workspace.files(), before)

    def test_workspace_prospective_count_allows_replacement_at_limit_but_rejects_new_extra_file(self):
        for index in range(maximum_website_files - 1):
            self.write(f"own-{index:03}.txt", b"Own")
        before = self.workspace.files()
        with self.assertRaises(AgentFileError):
            self.workspace.apply(self.change({"extra.txt": "Own extra"}))
        self.assertEqual(self.workspace.files(), before)
        self.workspace.apply(self.change({"own-198.txt": "Own replaced"}))
        self.assertEqual(len(self.workspace.files()), maximum_website_files)
        self.workspace.apply(self.change({"extra.txt": "Own replacement"}, ["own-198.txt"]))
        self.assertEqual(len(self.workspace.files()), maximum_website_files)
        self.assertEqual(self.workspace.files()["extra.txt"], b"Own replacement")

    def test_workspace_requires_entry_page_and_keeps_empty_change_idempotent(self):
        (self.workspace.site / "index.html").unlink()
        with self.assertRaises(AgentFileError):
            self.workspace.apply(self.change({"other.html": "Own other page"}))
        self.assertEqual(self.workspace.files(), {})
        self.workspace.apply(self.change({"index.html": "Own valid entry"}))
        original = self.workspace.fingerprint()
        self.assertEqual(self.workspace.apply(self.change()), self.workspace.snapshot())
        self.assertEqual(self.workspace.fingerprint(), original)
