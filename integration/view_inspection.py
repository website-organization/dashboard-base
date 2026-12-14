import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from flask import Flask

from app.build_artifact_state import build_state_summary
from app.website_inspection_access import inspection_authorization, valid_inspection_authorization
from app.website_inspection_status import inspection_execution_status
from app.website_project_browser import inspect_project_browser
from app.website_view_jobs import timestamp


class ViewInspectionCases(TestCase):
    def run_inspection(self, broken=False):
        progress = SimpleNamespace(state={}, build_id=3, verify=Mock())
        progress.save = lambda stage, **fields: progress.state.update(deepcopy(fields))
        pages = [{"id": str(i), "path": f"page{i}.html", "title": f"Seite {i}", "purpose": "privat"} for i in range(7)]
        context = {"round": 1, "results": {"5": {"data": {"design": {"pages": pages}}}}}
        calls, started = [], Event()
        group = Barrier(9 if broken else 10)

        def assess(prompt, schema, images, **options):
            fields = schema["properties"]
            calls.append((prompt, options["model"], options["reasoning_effort"]))
            if "numbers" in fields:
                self.assertEqual(set(prompt), {"pages", "instructions"})
                self.assertTrue(all(set(page) == {"number", "title"} for page in prompt["pages"]))
                options["request_observer"](json.dumps(prompt))
                snapshot = progress.state["iteration_browser"]["selection"]
                self.assertEqual(json.loads(snapshot["request"]), prompt)
                self.assertNotIn("finished_at", snapshot)
                answer = {"numbers": [1, 3, 5, 6, 7]}
                options["response_observer"](json.dumps(answer))
                return answer
            if "verdict" in fields:
                self.assertEqual(len(prompt["views"]), 10)
                self.assertTrue(all(set(view) == {"page", "width", "text"} for view in prompt["views"]))
                return {"verdict": "Fehler gefunden"}
            self.assertEqual(images, [b"bild"])
            started.set()
            group.wait(timeout=10)
            return {"text": "Navigation verdeckt." if prompt["path"] == "page0.html" and prompt["width"] == 390 else ""}

        def poll(view, *args):
            if view["path"] == "page6.html" and not started.is_set():
                return False
            if broken and view["path"] == "page0.html" and view["width"] == 390:
                raise ValueError("Keine Browserantwort")
            first = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
            view["browser"] = {
                "path": view["path"],
                "width": view["width"],
                "started_at": first,
                "finished_at": timestamp(),
                "events": [],
                "diagnostics": [],
                "stop": "time_limit",
            }
            return True

        with TemporaryDirectory() as temp, Flask(__name__).app_context():
            workspace = SimpleNamespace(root=Path(temp) / "eingabe")
            with (
                patch("app.website_view_models.assess_source_functions", side_effect=assess),
                patch("app.website_view_jobs.browser_directories", return_value=(Path(temp), Path(temp))),
                patch("app.website_view_jobs.publish_views") as publish,
                patch("app.website_view_jobs.poll_browser", side_effect=poll),
                patch("app.website_view_jobs.view_images", return_value=[b"bild"]),
            ):
                result = inspect_project_browser(progress, context, workspace, [])
                self.assertEqual(inspect_project_browser(progress, context, workspace, []), result)
            publish.assert_called_once()
        self.assertFalse(progress.state["iteration_browser"]["active"])
        return result, calls

    def test_parallel_credentials_expire_independently(self):
        app = Flask(__name__)
        app.secret_key = b"test"
        expires = (datetime.now(UTC) + timedelta(minutes=14)).isoformat()
        active = {identifier: expires for identifier in ("a" * 32, "b" * 32)}
        state = {"pipeline": {"round": 1, "phase": 4, "status": "RUNNING"}, "independent_website": True, "iteration_browser": {"active": active}}
        progress = SimpleNamespace(build_id=1, state=state)
        customer = SimpleNamespace(id=2, slug="kunde", access_code="code")
        build = SimpleNamespace(id=1, customer_id=2, review_summary=build_state_summary(state))
        publication = {"build_id": 1, "mode": "LIVE"}
        with (
            app.app_context(),
            patch("app.website_inspection_access.customer_consent", return_value=True),
            patch("app.website_inspection_access.database") as db,
        ):
            db.session.get.return_value = build
            tokens = [inspection_authorization(progress, customer, {"id": key, "expires_at": expires}).split()[1] for key in active]
            self.assertTrue(all(valid_inspection_authorization(customer, publication, token) for token in tokens))
            del active["a" * 32]
            build.review_summary = build_state_summary(state)
            self.assertFalse(valid_inspection_authorization(customer, publication, tokens[0]))
            self.assertTrue(valid_inspection_authorization(customer, publication, tokens[1]))

    def test_ten_independent_views_and_one_verdict(self):
        result, calls = self.run_inspection()
        self.assertEqual([model for _, model, _ in calls], ["gpt-6-luna"] * 12)
        self.assertEqual([effort for _, _, effort in calls], ["high", *(["medium"] * 10), "high"])
        self.assertEqual(result["view_inspection"]["verdict"], "Fehler gefunden")
        report = result["view_inspection"]
        selection = report["selection"]
        self.assertEqual(json.loads(selection["request"]), calls[0][0])
        self.assertEqual(json.loads(selection["output"]), {"numbers": [1, 3, 5, 6, 7]})
        self.assertEqual(selection["model"], calls[0][1])
        self.assertEqual(selection["reasoning_effort"], calls[0][2])
        for start, end in zip(
            (report["started_at"], selection["started_at"], selection["finished_at"], report["checking_started_at"]),
            (selection["started_at"], selection["finished_at"], report["checking_started_at"], report["finished_at"]),
            strict=True,
        ):
            self.assertLessEqual(start, end)
        for page in result["view_inspection"]["pages"]:
            self.assertEqual({view["width"] for view in page["views"]}, {390, 1440})
            for view in page["views"]:
                self.assertLessEqual(view["luna"]["started_at"], view["luna"]["finished_at"])
        areas = {"implementation": result, "capture": {"status": "PASSED"}, "mapping": {"status": "PASSED"}}
        self.assertEqual(inspection_execution_status(areas), "COMPLETED")

    def test_missing_view_keeps_other_results_without_a_verdict(self):
        result, calls = self.run_inspection(broken=True)
        self.assertEqual(len(calls), 10)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(len(result["execution_errors"]), 1)
        self.assertNotIn("verdict", result["view_inspection"])
        self.assertEqual(sum("text" in v["luna"] for p in result["view_inspection"]["pages"] for v in p["views"]), 9)
