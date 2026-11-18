from copy import deepcopy

from app.agent_apply import apply_agent_response
from app.agent_files import AgentFileError
from app.agent_media import media_changes, source_media_plan
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_limits import maximum_website_files
from app.website_validation import SiteValidationError


class WorkspaceMediaPlanCases(WorkspaceCase):
    def setUp(self):
        super().setUp()
        self.url = "https://own.example.invalid/own.png"
        self.source = {"pages": [{"media": [{"url": self.url}]}]}

    def test_media_plan_preserves_declared_source_and_separates_text_deletion_and_media_paths(self):
        entry = {"path": "media/own.png", "url": self.url}
        response = self.change({"index.html": "Own changed"}, ["obsolete.txt"])
        original = deepcopy([entry, self.source, response])
        self.assertEqual(source_media_plan([entry], self.source, response), [entry])
        self.assertEqual([entry, self.source, response], original)
        for plan in [[{**entry, "url": "https://other.example.invalid/own.png"}], [{**entry, "path": "index.html"}]]:
            with self.subTest(plan=plan), self.assertRaises(AgentFileError):
                source_media_plan(plan, self.source, response)
        with self.assertRaises(AgentFileError):
            source_media_plan([entry], self.source, self.change(deleted=["media/own.png"]))

    def test_media_plan_shape_url_identity_and_list_count_boundaries(self):
        valid = {"path": "own.png", "url": self.url}
        for plan in [None, {}, [None], [{**valid, "extra": True}], [valid, valid], [{**valid, "path": "../own.png"}]]:
            with self.subTest(plan=plan), self.assertRaises(AgentFileError):
                media_changes(plan)
        for url in [
            None,
            "",
            "file:///own.png",
            "https://user:pw@own.example.invalid/own.png",
            "https://own.example.invalid:444/own.png",
            self.url + "\n",
        ]:
            with self.subTest(url=url), self.assertRaises(AgentFileError):
                media_changes([{**valid, "url": url}])
        for size in [4095, 4096, 4097]:
            url = self.url + "x" * (size - len(self.url))
            with self.subTest(url_bytes=size):
                if size > 4096:
                    with self.assertRaises(AgentFileError):
                        media_changes([{**valid, "url": url}])
                else:
                    self.assertEqual(media_changes([{**valid, "url": url}])[0]["url"], url)
        for count in [maximum_website_files - 1, maximum_website_files, maximum_website_files + 1]:
            entries = [{"path": f"own-{index}.png", "url": self.url} for index in range(count)]
            with self.subTest(count=count):
                if count > maximum_website_files:
                    with self.assertRaises(AgentFileError):
                        media_changes(entries)
                else:
                    self.assertEqual(len(media_changes(entries)), count)

    def test_media_plan_accepts_only_exact_original_media_links(self):
        urls = ["https://own.example.invalid/large.JPG?version=2", "https://own.example.invalid/original.svg"]
        urls.append("https://own.example.invalid/cmsimage.asp?id=5&size=3")
        links = [{"url": url} for url in [*urls, "https://own.example.invalid/page.html"]]
        source = {"pages": [{"media": [{"url": urls[2].replace("size=3", "size=2")}], "links": links}]}
        response = self.change({"index.html": "Own index"})
        for url, path in zip(urls, ["assets/large.jpg", "assets/original.svgz", "assets/full.jpg"], strict=True):
            entry = {"path": path, "url": url}
            self.assertEqual(source_media_plan([entry], source, response), [entry])
            with self.assertRaises(AgentFileError) as failure:
                source_media_plan([entry], source, self.change(deleted=[path]))
            self.assertEqual(failure.exception.path, path)
        invalid = [urls[0].replace("version=2", "version=3"), "https://own.example.invalid/page.html", urls[2].replace("id=5", "id=6")]
        for url in invalid:
            before = self.workspace.files()
            with self.subTest(url=url), self.assertRaises(SiteValidationError) as failure:
                apply_agent_response(self.workspace, source, {**response, "media": [{"path": "own.png", "url": url}]})
            self.assertEqual(failure.exception.feedback["issues"][0]["path"], "own.png")
            self.assertEqual(self.workspace.files(), before)

    def test_media_plan_combined_change_count_has_one_shared_limit(self):
        response = self.change({"index.html": "Own index"})
        for count in [maximum_website_files - 2, maximum_website_files - 1, maximum_website_files]:
            entries = [{"path": f"own-{index}.png", "url": self.url} for index in range(count)]
            with self.subTest(total=count + 1):
                if count == maximum_website_files:
                    with self.assertRaises(AgentFileError):
                        source_media_plan(entries, self.source, response)
                else:
                    self.assertEqual(source_media_plan(entries, self.source, response), entries)

    def test_agent_apply_separates_media_plan_and_performs_actual_file_changes(self):
        response = {**self.change({"index.html": "Own generated"}), "media": [{"path": "own.png", "url": self.url}]}
        plan = apply_agent_response(self.workspace, self.source, response)
        self.assertEqual(plan, [{"path": "own.png", "url": self.url}])
        self.assertNotIn("media", response)
        self.assertEqual(self.workspace.files(), {"index.html": b"Own generated"})

    def test_agent_apply_invalid_media_or_text_produces_structured_feedback_without_mutation(self):
        for response in [
            {**self.change({"index.html": "Own new"}), "media": [{"path": "own.png", "url": "https://other.example.invalid/own.png"}]},
            {**self.change({"index.html": "x" * 151}), "media": []},
        ]:
            before = self.workspace.files()
            with self.subTest(response=response), self.assertRaises(SiteValidationError) as failure:
                apply_agent_response(self.workspace, self.source, response)
            self.assertEqual(failure.exception.feedback["step"], "agent-output")
            self.assertEqual(failure.exception.feedback["issues"][0]["code"], "invalid-file-response")
            self.assertEqual(self.workspace.files(), before)
