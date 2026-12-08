from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from app.agent_app_server_transport import server_failure
from app.agent_errors import CodexExecutionError, CodexUsageLimit
from app.website_media_goal import run_media_goal


class MediaGoalObjectiveCases(TestCase):
    def test_long_media_instructions_reach_the_model_without_exceeding_the_goal_limit(self):
        for length in (4000, 4001, 12000):
            with self.subTest(length=length):
                self.check_objective(length)

    def check_objective(self, length):
        with TemporaryDirectory() as temporary:
            objective = "Vollständiger Bildauftrag: " + "a" * length + " Abnahmekriterien und Referenzen."
            calls = []
            case = self

            class Server:
                events = {"test": []}

                def request(self, method, params, deadline, **options):
                    calls.append((method, params))
                    if method == "thread/start":
                        return {"thread": {"id": "test"}}
                    if method == "thread/goal/set":
                        case.assertLessEqual(len(params["objective"]), 4000)
                        return {"goal": {"status": "active"}}
                    if method == "turn/start":
                        return {"turn": {"id": "turn"}}
                    return {}

                def wait(self, events, deadline):
                    return {"method": "turn/completed", "params": {"turn": {"status": "completed"}}}

                def release(self, *args):
                    return None

            access = SimpleNamespace(directory=Path(temporary), original=None, approved={"id": "1"}, requires_review=False, tools=lambda: [])
            with patch("app.website_media_goal.mapping_server", return_value=Server()):
                result = run_media_goal(
                    {"CODEX_BINARY": "own-objective-test", "CODEX_TIMEOUT": 10}, access, objective, "Vollständige Regeln", lambda **values: None
                )
            self.assertEqual(result, {"id": "1"})
            turn = next(params for method, params in calls if method == "turn/start")
            self.assertEqual(turn["input"][0]["text"], objective)
            self.assertEqual(turn["model"], "gpt-6.1-terra")
            self.assertFalse(any(method == "thread/goal/get" for method, _ in calls))

    def test_structured_server_error_retains_the_concrete_reason(self):
        reason = "goal objective must be at most 4000 characters"
        error = server_failure({"code": -32600, "message": reason})
        self.assertIsInstance(error, CodexExecutionError)
        self.assertIn(reason, str(error))
        self.assertIsInstance(server_failure({"message": "usage limit exceeded"}), CodexUsageLimit)
