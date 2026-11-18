from copy import deepcopy
from types import SimpleNamespace

from app.agent_prompt_snapshot import prompt_snapshot
from app.source_brief import repair_source
from app.test_cases.source_fixtures import source_page
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_generation import apply_repair_response
from app.website_validation import SiteValidationError


class RepairMediaCases(WorkspaceCase):
    def progress(self):
        plan = [
            {"path": "assets/keep.png", "url": "https://own.invalid/keep.png"},
            {"path": "assets/old.jpg", "url": "https://own.invalid/original.asp?id=1"},
        ]
        source = {"pages": [{"media": [{"url": entry["url"]} for entry in plan]}]}
        return SimpleNamespace(state={"source": source, "media_plan": plan})

    def test_partial_media_repair_preserves_other_plans_and_deletes_only_known_pending_paths(self):
        progress = self.progress()
        self.write("assets/keep.png", b"Own retained media")
        response = {
            **self.change({"index.html": '<img src="assets/new.png" />'}, ["assets/old.jpg"]),
            "media": [{"path": "assets/new.png", "url": progress.state["media_plan"][1]["url"]}],
        }
        before = deepcopy((progress.state, response))
        result = apply_repair_response(progress, self.workspace, response)
        self.assertEqual(result, [progress.state["media_plan"][0], response["media"][0]])
        self.assertEqual(self.workspace.files()["assets/keep.png"], b"Own retained media")
        self.assertEqual((progress.state, response), before)
        progress.state["media_plan"] = result
        result = apply_repair_response(progress, self.workspace, {**self.change({"index.html": "Own text correction"}), "media": []})
        self.assertEqual(result, progress.state["media_plan"])

    def test_media_repair_keeps_unknown_deletion_and_foreign_source_protection(self):
        progress = self.progress()
        for response in [
            {**self.change({"index.html": "Own new"}, ["assets/unknown.jpg"]), "media": []},
            {**self.change({"index.html": "Own new"}), "media": [{"path": "own.png", "url": "https://other.invalid/own.png"}]},
        ]:
            before = (self.workspace.files(), deepcopy(progress.state))
            with self.subTest(response=response), self.assertRaises(SiteValidationError):
                apply_repair_response(progress, self.workspace, response)
            self.assertEqual((self.workspace.files(), progress.state), before)

    def test_media_feedback_includes_referencing_html_and_actual_original_page(self):
        entries = [
            {"path": "index.html", "content": "<p>Own index</p>", "sha256": "a" * 64},
            {"path": "pages/page-13.html", "content": '<img src="../assets/%6Fld.jpg" />', "sha256": "b" * 64},
            {"path": "pages/other.html", "content": "<p>Own other</p>", "sha256": "c" * 64},
        ]
        feedback = {"step": "media", "issues": [{"path": "assets/old.jpg"}]}
        snapshot = prompt_snapshot(SimpleNamespace(snapshot=lambda: entries), {"validation_feedback": feedback})
        self.assertIn("content", snapshot[1])
        self.assertNotIn("content", snapshot[2])
        progress = self.progress()
        pages = [source_page("<p>Own source</p>", f"https://own.invalid/{index}") for index in range(13)]
        pages[-1]["media"] = [{"url": progress.state["media_plan"][1]["url"]}]
        selected = repair_source({"source_url": pages[0]["url"], "pages": pages}, feedback, progress.state["media_plan"])
        self.assertEqual([page["source_page_index"] for page in selected["pages"]], [12])
