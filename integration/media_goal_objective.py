import base64
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.admin_media_access import AdminMediaAccess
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
            output = BytesIO()
            Image.new("RGB", (40, 30), "blue").save(output, format="PNG")
            generated = {"type": "imageGeneration", "status": "completed", "result": base64.b64encode(output.getvalue()).decode()}

            class Server:
                events = {"test": []}

                def request(self, method, params, deadline, **options):
                    calls.append((method, params))
                    if method == "thread/start":
                        return {"thread": {"id": "test"}}
                    if method == "turn/start":
                        return {"turn": {"id": "turn"}}
                    return {}

                def wait(self, events, deadline):
                    return {"method": "item/completed", "params": {"item": generated}}

                def release(self, *args):
                    return None

            access = AdminMediaAccess(Path(temporary), None, lambda **values: None, [], {"format": "PNG", "aspect_ratio": "4:3"})
            with patch("app.website_media_goal.mapping_server", return_value=Server()):
                result = run_media_goal(
                    {"CODEX_BINARY": "own-objective-test", "CODEX_TIMEOUT": 10}, access, objective, "Vollständige Regeln", lambda **values: None
                )
            self.assertEqual(result["status"], "SELECTED")
            self.assertEqual(sum(method == "turn/start" for method, _ in calls), 1)
            self.assertFalse(any(method == "thread/goal/set" for method, _ in calls))
            turn = next(params for method, params in calls if method == "turn/start")
            self.assertIn(objective, turn["input"][0]["text"])
            self.assertEqual(turn["model"], "gpt-6.1-terra")
            self.assertFalse(any(method == "thread/goal/get" for method, _ in calls))

    def test_structured_server_error_retains_the_concrete_reason(self):
        reason = "goal objective must be at most 4000 characters"
        error = server_failure({"code": -32600, "message": reason})
        self.assertIsInstance(error, CodexExecutionError)
        self.assertIn(reason, str(error))
        self.assertIsInstance(server_failure({"message": "usage limit exceeded"}), CodexUsageLimit)
