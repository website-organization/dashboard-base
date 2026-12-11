from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event, RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app import create_app
from app.goal_tool_dispatcher import GoalToolDispatcher
from app.website_file_claims import WebsiteFileClaims
from app.website_goal_access import WebsiteGoalAccess
from app.website_goal_session import run_implementation_goal


class GoalWriteRecoveryCases(TestCase):
    def test_slow_formatting_allows_other_page_claims_and_detects_changed_revision(self):
        started, finish = Event(), Event()
        with TemporaryDirectory() as directory:
            site = Path(directory)
            workspace = SimpleNamespace(site=site, root=site)
            claims, lock = WebsiteFileClaims(site), RLock()
            first = WebsiteGoalAccess(workspace, {}, {"id": "first", "path": "first.html"}, claims, "first", lock, Event())
            other = WebsiteGoalAccess(workspace, {}, {"id": "other", "path": "other.html"}, claims, "other", lock, Event())
            name = "src/pages/first/main.tsx"
            first.call("claim_files", {"paths": [name]})

            def format_files(workspace, files):
                started.set()
                if not finish.wait(3):
                    raise RuntimeError("Dateireservierung wartet auf fremde Formatierung")
                return files

            with patch("app.website_goal_access.formatted_goal_files", side_effect=format_files), ThreadPoolExecutor(2) as executor:
                writing = executor.submit(first.write, [{"path": name, "content": "export default 1;"}], [])
                try:
                    self.assertTrue(started.wait(3))
                    result = executor.submit(other.call, "claim_files", {"paths": ["src/pages/other/main.tsx"]}).result(timeout=2)
                    self.assertFalse(result["busy"])
                    target = site / name
                    target.parent.mkdir(parents=True)
                    target.write_text("Changed revision")
                finally:
                    finish.set()
                with self.assertRaisesRegex(ValueError, "Dateistand hat sich geändert"):
                    writing.result(timeout=3)
                self.assertEqual(target.read_text(), "Changed revision")

    def test_formatter_failure_never_publishes_partial_source(self):
        with TemporaryDirectory() as directory:
            site = Path(directory)
            workspace = SimpleNamespace(site=site, root=site, apply=Mock())
            access = WebsiteGoalAccess(workspace, {}, {"id": "first", "path": "first.html"}, WebsiteFileClaims(site), "own", RLock(), Event())
            name = "src/pages/first/main.tsx"
            access.call("claim_files", {"paths": [name]})
            with (
                patch("app.website_goal_access.formatted_goal_files", side_effect=ValueError("Invalid TSX")),
                self.assertRaisesRegex(ValueError, "Invalid TSX"),
            ):
                access.write([{"path": name, "content": "Invalid TSX"}], [])
            workspace.apply.assert_not_called()
            self.assertFalse((site / name).exists())

    def test_blocked_goal_restarts_from_delivered_claim_without_saved_entry_or_matching_model_phrase(self):
        application = create_app({"TESTING": True})
        for call_succeeded in (True, False):
            with self.subTest(call_succeeded=call_succeeded), TemporaryDirectory() as directory, application.app_context():
                site = Path(directory)
                access = SimpleNamespace(
                    entry="src/pages/home/main.tsx",
                    page={"id": "home"},
                    workspace=SimpleNamespace(site=site),
                    written=set(),
                    validation=None,
                    claims=Mock(),
                    owner="own",
                    tools=lambda: [],
                    call=Mock(side_effect=[ValueError("Datei fehlt"), {"status": "PASSED"}]),
                )
                tools = Mock()
                tools.busy.return_value = False
                tools.outcomes.return_value = [{"tool": "claim_files", "result": {"success": call_succeeded}}]
                server = Mock()
                server.events = {"own": Queue()}
                server.wait.side_effect = [
                    {"method": "item/completed", "params": {"item": {"text": "Beendet"}}},
                    {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                    {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                ]
                server.request.side_effect = [
                    {"thread": {"id": "own"}},
                    {"goal": {"status": "active"}},
                    {"goal": {"status": "blocked"}},
                    {"goal": {"status": "active"}},
                    {"goal": {"status": "complete"}},
                    {},
                ]
                workspace = SimpleNamespace(root=site, site=site)
                updates = []
                with (
                    patch("app.website_goal_session.mapping_server", return_value=server),
                    patch("app.website_goal_session.GoalToolDispatcher", return_value=tools),
                ):
                    result = run_implementation_goal(
                        {"CODEX_BINARY": "test", "CODEX_TIMEOUT": 5}, workspace, access, "Seite", "Regeln", updates.append
                    )
                self.assertEqual(result["validation"]["status"], "PASSED")
                recovery = next(update["runner_tool_recovery"] for update in updates if "runner_tool_recovery" in update)
                self.assertFalse(recovery["entry_exists"])
                self.assertEqual(recovery["outcomes"], tools.outcomes.return_value)
                goals = [call.args[1] for call in server.request.call_args_list if call.args[0] == "thread/goal/set"]
                self.assertEqual([goal["threadId"] for goal in goals], ["own", "own"])

    def test_claim_response_is_delivered_while_write_executor_is_busy(self):
        started, finish, claimed = Event(), Event(), Event()

        def reply(message):
            if message["params"]["tool"] == "write_website_files":
                started.set()
                if not finish.wait(3):
                    raise RuntimeError("Reservierung wartet auf Schreib-Thread")
            else:
                claimed.set()
            return {"success": True}

        with create_app({"TESTING": True}).app_context(), ThreadPoolExecutor(1) as executor:
            server = SimpleNamespace(events={"own": Queue()})
            dispatcher = GoalToolDispatcher(server, "own", reply)
            with patch("app.goal_tool_dispatcher.mutation_executor", executor):
                try:
                    dispatcher.submit({"id": 1, "params": {"tool": "write_website_files"}})
                    self.assertTrue(started.wait(3))
                    dispatcher.submit({"id": 2, "params": {"tool": "claim_files"}})
                    self.assertTrue(claimed.wait(2))
                finally:
                    finish.set()
                    dispatcher.close()
            self.assertCountEqual([entry["tool"] for entry in dispatcher.outcomes()], ["write_website_files", "claim_files"])
