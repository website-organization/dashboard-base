import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_cli import generate_changes
from app.agent_files import AgentFileError
from app.agent_prompt_snapshot import prompt_snapshot
from app.test_cases.workspace_fixtures import WorkspaceCase
from app.website_validation import validation_feedback


class RepairContextCases(WorkspaceCase):
    def test_lint_repair_keeps_the_concrete_validator_explanation_without_full_tool_output(self):
        diagnostic = (
            "private unrelated tool output\n/root/all_websites/own-site/pages/page-7.html\n"
            "  11:25 error Prefer to use the native <section> element prefer-native-element\n"
        )
        feedback = validation_feedback(diagnostic, "/root", "own-site", "lint")
        self.assertEqual(
            feedback,
            {
                "step": "lint",
                "issues": [
                    {
                        "path": "pages/page-7.html",
                        "code": "prefer-native-element",
                        "line": 11,
                        "column": 25,
                        "message": "Prefer to use the native <section> element",
                    }
                ],
            },
        )
        self.assertNotIn("private", json.dumps(feedback))

    def entries(self):
        content = "\n".join("<p>Eigener Originalinhalt " + "ä" * 100 + "</p>" for _ in range(100))
        names = ["index.html", "pages/page-6-abschnitt-2.html", "assets/main.css", "assets/main.ts"]
        names += [f"pages/page-{index}.html" for index in range(2, 102)]
        return [{"path": path, "sha256": "b" * 64, "content": content} for path in names]

    def test_repair_context_keeps_reported_sections_and_inventory_without_sending_unrelated_html(self):
        entries = self.entries()
        before = deepcopy(entries)
        workspace = SimpleNamespace(snapshot=lambda: entries)
        brief = {"validation_feedback": {"step": "content", "issues": [{"path": "pages/page-6.html"}]}}
        result = prompt_snapshot(workspace, brief)
        selected = {entry["path"] for entry in result if "content" in entry}
        self.assertEqual(selected, {"index.html", "pages/page-6.html", "pages/page-6-abschnitt-2.html", "assets/main.css", "assets/main.ts"})
        self.assertGreater(len(json.dumps(entries, ensure_ascii=True)), 1048576)
        self.assertLess(len(json.dumps(result, ensure_ascii=True)), 1048576)
        self.assertEqual(len(result), len(entries))
        self.assertEqual(entries, before)
        for original, current in zip(entries, result, strict=True):
            self.assertEqual(current["sha256"], original["sha256"])
            if current["path"] not in selected:
                self.assertEqual(current["bytes"], len(original["content"].encode()))
        self.assertEqual(prompt_snapshot(workspace, {}), before)

    def test_cli_rejects_oversized_prompt_before_starting_an_agent_or_writing_protocol_files(self):
        with TemporaryDirectory() as location:
            workspace = SimpleNamespace(root=Path(location), slug="own-site", snapshot=self.entries, fingerprint=lambda: "own-hash")
            authenticated = SimpleNamespace(returncode=0, stdout=b"ChatGPT", stderr=b"")
            with (
                patch("app.agent_cli.shutil.which", return_value="/own/codex"),
                patch("app.agent_cli.subprocess.run", return_value=authenticated),
                patch("app.agent_cli.subprocess.Popen") as launch,
                self.assertRaises(AgentFileError),
            ):
                generate_changes(workspace, {"slug": "own-site", "oversized": "ä" * 12000000})
            launch.assert_not_called()
            self.assertEqual(list(workspace.root.iterdir()), [])
