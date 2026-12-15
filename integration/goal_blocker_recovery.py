from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from flask import Flask

from app.agent_errors import CodexExecutionError
from app.website_goal_session import run_implementation_goal


class GoalBlockerRecoveryCases(TestCase):
    def test_image_and_font_blocker_receives_targeted_recovery_and_needs_its_own_completion(self):
        for completes in (True, False):
            with self.subTest(completes=completes), TemporaryDirectory() as directory, Flask(__name__).app_context():
                site = Path(directory)
                entry = "src/pages/own/main.tsx"
                (site / entry).parent.mkdir(parents=True)
                (site / entry).write_text("export default 1;")
                validation = {"status": "PASSED", "entry": entry}
                access = SimpleNamespace(
                    entry=entry,
                    page={"id": "own"},
                    supports_image_inspection=True,
                    workspace=SimpleNamespace(site=site),
                    written={entry},
                    validation=validation,
                    claims=Mock(),
                    owner="own",
                    call=Mock(return_value=validation),
                    tools=lambda: [],
                )
                tools = Mock()
                tools.busy.return_value = False
                tools.outcomes.return_value = [{"tool": "claim_files", "result": {"success": True}}]
                server = Mock()
                server.events = {"own": Queue()}
                answer = "Bildzugriff scheitert mit bwrap. Lokale Schriftdateien fehlen. Programmtext bleibt offen."
                server.wait.side_effect = [
                    {"method": "item/completed", "params": {"item": {"text": answer}}},
                    {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                    {"method": "turn/started", "params": {"turn": {"id": "second"}}},
                    {"method": "item/completed", "params": {"item": {"text": "Erledigt" if completes else answer}}},
                    {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                ]
                server.request.side_effect = [
                    {"thread": {"id": "own"}},
                    {"goal": {"status": "active"}},
                    {"goal": {"status": "blocked"}},
                    {"goal": {"status": "active"}},
                    {"goal": {"status": "complete" if completes else "blocked"}},
                    {},
                ]
                updates = []
                with (
                    patch("app.website_goal_session.mapping_server", return_value=server),
                    patch("app.website_goal_session.GoalToolDispatcher", return_value=tools),
                ):
                    arguments = (
                        {"CODEX_BINARY": "own", "CODEX_TIMEOUT": 5},
                        SimpleNamespace(root=site, site=site),
                        access,
                        "Seite",
                        "Regeln",
                        updates.append,
                    )
                    if completes:
                        self.assertEqual(run_implementation_goal(*arguments)["validation"], validation)
                    else:
                        with self.assertRaises(CodexExecutionError):
                            run_implementation_goal(*arguments)
                recoveries = [update["runner_blocker_recovery"] for update in updates if "runner_blocker_recovery" in update]
                self.assertEqual(len(recoveries), 1)
                self.assertEqual(recoveries[0]["kind"], "image_and_fonts")
                self.assertIn("inspect_website_image", recoveries[0]["instruction"])
                self.assertIn("Systemschrift-Fallback", recoveries[0]["instruction"])
                self.assertFalse(any("runner_tool_recovery" in update for update in updates))
