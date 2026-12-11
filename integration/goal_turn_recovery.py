from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event, Lock
from types import SimpleNamespace
from unittest.mock import Mock, patch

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
