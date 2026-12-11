from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event, Lock
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.agent_errors import CodexExecutionError
from app.website_goal_session import run_implementation_goal
from integration.support import IntegrationCase


class GoalTurnRecoveryCases(IntegrationCase):
    def test_auto_continuation_keeps_pumping_tool_requests_across_turns(self):
        queue, fast, lock = Queue(), Event(), Lock()
        responses, methods = [], []

        class Server:
            events = {"own": queue}
            complete = False

            def request(self, method, params, deadline, **options):
                methods.append(method)
                if method == "thread/start":
                    return {"thread": {"id": "own"}}
                if method == "thread/goal/set":
                    queue.put({"method": "turn/started", "params": {"turn": {"id": "first"}}})
                    for identifier in ("slow", "fast"):
                        queue.put({"method": "item/tool/call", "id": identifier, "params": {"tool": identifier, "arguments": {}, "turnId": "first"}})
                    queue.put({"method": "turn/completed", "params": {"turn": {"id": "first", "status": "completed"}}})
                    queue.put({"method": "turn/started", "params": {"turn": {"id": "second"}}})
                    return {"goal": {"status": "active"}}
                if method == "thread/goal/get":
                    return {"goal": {"status": "complete" if self.complete else "active"}}
                return {}

            def wait(self, events, deadline):
                message = events.get(timeout=5)
                if isinstance(message, BaseException):
                    raise message
                return message

            def send(self, message):
                with lock:
                    responses.append(message)
                    if len(responses) == 2:
                        self.complete = True
                        queue.put({"method": "turn/completed", "params": {"turn": {"id": "second", "status": "completed"}}})

            def release(self, *arguments):
                return None

        def call(name, arguments):
            if name == "slow" and not fast.wait(3):
                raise RuntimeError("Werkzeuganfragen werden nicht unabhängig verarbeitet")
            if name == "fast":
                fast.set()
            return {"status": "PASSED"} if name == "validate_implementation" else name

        with TemporaryDirectory() as temporary, self.application.app_context():
            workspace = SimpleNamespace(root=Path(temporary), site=Path(temporary))
            access = SimpleNamespace(call=call, written=set(), validation=None, claims=SimpleNamespace(release=Mock()), owner="own", tools=lambda: [])
            with patch("app.website_goal_session.mapping_server", return_value=Server()):
                result = run_implementation_goal(
                    {"CODEX_BINARY": "own-protocol-check", "CODEX_TIMEOUT": 10}, workspace, access, "Own page goal", "Own rules", lambda value: None
                )
        self.assertEqual(result["validation"], {"status": "PASSED"})
        self.assertCountEqual([row["id"] for row in responses], ["slow", "fast"])
        self.assertNotIn("turn/start", methods)

    def test_blocked_page_receives_saved_validation_result_in_same_goal(self):
        entry = "src/pages/plattform/main.tsx"
        passed = {"status": "PASSED", "entry": entry}
        failure = ValueError("Import fehlt in main.tsx")
        cases = [
            ("Speichern und Validieren liefern keine Werkzeugantwort.", passed, "erfolgreich validiert"),
            ("TOOL_RESPONSE_MISSING validate_implementation", failure, str(failure)),
            ("Originalinhalt fehlt", None, None),
        ]
        for answer, check, expected in cases:
            with self.subTest(answer=answer), TemporaryDirectory() as temporary, self.application.app_context():
                workspace = SimpleNamespace(root=Path(temporary), site=Path(temporary))
                path = workspace.site / entry
                path.parent.mkdir(parents=True)
                path.write_text("export default function Page() { return null }")
                access = SimpleNamespace(
                    entry=entry,
                    workspace=workspace,
                    page={"id": "plattform"},
                    written={entry},
                    validation=None,
                    claims=Mock(),
                    owner="own",
                    call=Mock(side_effect=[check, passed]),
                    tools=lambda: [],
                )
                server, updates = Mock(), []
                server.events = {"own": Queue()}
                server.wait.side_effect = [
                    {"method": "item/completed", "params": {"item": {"text": answer}}},
                    {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                    {"method": "turn/started", "params": {"turn": {"id": "second"}}},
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
                arguments = ({"CODEX_BINARY": "test", "CODEX_TIMEOUT": 5}, workspace, access, "Checkliste", "Regeln", updates.append)
                with patch("app.website_goal_session.mapping_server", return_value=server):
                    if expected is None:
                        with self.assertRaises(CodexExecutionError):
                            run_implementation_goal(*arguments)
                        access.call.assert_not_called()
                        continue
                    result = run_implementation_goal(*arguments)
                goals = [call.args[1] for call in server.request.call_args_list if call.args[0] == "thread/goal/set"]
                self.assertEqual([goal["threadId"] for goal in goals], ["own", "own"])
                self.assertIn(expected, goals[1]["objective"])
                recorded = next(update["runner_validation"] for update in updates if "runner_validation" in update)
                self.assertEqual(recorded, passed if check == passed else {"status": "FAILED", "error": str(failure)})
                self.assertEqual(result["validation"], passed)
