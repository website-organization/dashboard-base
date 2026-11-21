from copy import deepcopy
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from app.agent_workspace import AgentWorkspace
from app.database import database
from app.function_case_protocol import validate_function_plan
from app.function_result_protocol import function_view_checks
from app.source_function_execution import run_source_function_checks
from app.source_function_forms import source_function_forms
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_function_plan import prepare_source_function_plans
from app.source_function_receipt import source_function_receipt
from app.source_image_urls import source_image_urls
from app.source_media_scope import source_media_scope
from app.website_form_verification import form_verification_serializer
from integration.form_verification_fixtures import FormVerificationCase


class FormFunctionProofCases(FormVerificationCase):
    def test_only_the_verified_session_challenge_is_exempt_from_static_image_identity(self):
        page = self.original["pages"][0]
        review = {"source": self.original, "form_backend_id": self.build.id}
        self.assertEqual(source_media_scope(review, page), [])
        self.assertEqual(source_image_urls(self.original, variants=False), [])
        for altered in [
            {**page, "forms": []},
            {**page, "forms": [{**page["forms"][0], "action": page["forms"][0]["action"] + "&extra=1"}]},
            {**page, "media": [*page["media"], {"kind": "img", "url": "https://example.org/ordinary.png"}]},
        ]:
            with self.subTest(page=altered), self.assertRaisesRegex(ValueError, "Originalbilder"):
                source_media_scope(review, altered)
        unrelated = {"pages": [{**page, "forms": []}]}
        self.assertIn(page["media"][0]["url"], source_image_urls(unrelated, variants=False))
        self.backend.enabled = False
        with self.assertRaisesRegex(ValueError, "Formularserver"):
            source_media_scope(review, page)

    def form_plan(self):
        return {
            "capabilities": [{"id": "p0:form0", "status": "CASES_REQUIRED", "reason": "Originalformular bedienen", "case_ids": ["form"]}],
            "cases": [
                {
                    "id": "form",
                    "path": "index.html",
                    "description": "Originalfelder und echte signierte Übermittlungsprüfung",
                    "steps": [
                        {"kind": "visible", "selector": "form", "value": "", "attribute": ""},
                        {"kind": "form", "selector": "form", "value": "p0:form0", "attribute": ""},
                        {"kind": "visible", "selector": "[role=status]", "value": "", "attribute": ""},
                    ],
                }
            ],
        }

    def test_real_server_receipts_bind_both_views_and_reject_changed_inputs_signatures_tasks_versions_and_replayed_captchas(self):
        self.prepare_reader()
        self.build.review = {**self.build.review, "validated_release": self.publication}
        database.session.commit()
        plan, inventory = self.form_plan(), source_function_inventory(self.original)
        page = inventory["pages"][0]
        weakened = deepcopy(plan)
        weakened["cases"][0]["steps"][1]["kind"] = "click"
        with self.assertRaisesRegex(ValueError, "Übermittlungsnachweis"):
            validate_function_plan(weakened, inventory)
        contract = source_function_forms(self.build.review, plan, page)[0]
        views = []
        for width in [1440, 390]:
            self.assertEqual(self.client.get(self.path + "/challenge.png", base_url=self.base, headers=self.headers).status_code, 200)
            self.clock.return_value += 3
            response = self.verify()
            self.assertEqual(response.status_code, 200)
            fields = {"email": "own-visitor@example.invalid", "nachricht": "Eigene Prüfung"}
            result = {"id": "form", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 3000}
            form = {name: contract[name] for name in ["id", "case_id", "contract_sha256"]}
            form.update(receipt=response.headers["X-Website-Form-Verification"], fields=fields)
            views.append({"width": width, "cases": [result], "checks": dict(function_view_checks), "forms": [form]})
        proof = {
            "id": self.current["id"],
            "build_id": self.build.id,
            "page_index": 0,
            "source_sha256": inventory["source_sha256"],
            "plan_sha256": inventory_digest(plan),
            "checked_at": datetime.now(UTC).isoformat(),
            "views": views,
            "status": "PASSED",
            "error": None,
        }
        checked = source_function_receipt(deepcopy(proof), self.current, self.build.id, plan, inventory, page)
        self.assertTrue(all(view["forms"][0]["comparison"]["status"] == "PASSED" for view in checked["views"]))
        execution = {"pages": {"0": checked}, "current": None, "identity": {}, "attempts": {}}
        with (
            patch("app.source_function_execution.source_function_review_error", return_value="pending"),
            patch("app.source_function_execution.function_execution_context", return_value=(inventory, {"0": plan}, execution)),
            patch("app.source_function_execution.browser_directories", return_value=(self.directory, self.directory)),
            patch("app.source_function_execution.validate_source_function_review"),
            patch("app.source_function_execution.save_function_execution") as saver,
        ):
            run_source_function_checks(self.build, self.customer, self.publication)
        saver.assert_called_once()
        for change in ["signature", "fields", "missing", "task", "time", "replay", "backend"]:
            candidate = deepcopy(proof)
            form = candidate["views"][0]["forms"][0]
            with self.subTest(change=change), self.assertRaises(ValueError):
                if change == "signature":
                    form["receipt"] = "bad." + form["receipt"]
                elif change == "fields":
                    form["fields"]["nachricht"] = "Andere Eingaben"
                elif change == "missing":
                    candidate["views"][0]["forms"] = []
                elif change == "replay":
                    candidate["views"][1]["forms"][0]["receipt"] = form["receipt"]
                elif change == "backend":
                    self.backend.version += 1
                    database.session.commit()
                else:
                    receipt = form_verification_serializer().loads(form["receipt"])
                    if change == "task":
                        receipt["task_id"] = "a" * 32
                    else:
                        receipt["checked_at"] = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
                    form["receipt"] = form_verification_serializer().dumps(receipt)
                source_function_receipt(candidate, self.current, self.build.id, plan, inventory, page)
        self.assert_no_messages()

    def test_changed_form_backend_version_invalidates_the_website_identity_without_reassessing_unchanged_page_mapping(self):
        self.prepare_reader()
        workspace = AgentWorkspace(self.directory / "own-function-workspace", "own-form")
        workspace.apply({"files": [{"path": "index.html", "content": "<form></form>"}], "delete": []})
        progress = SimpleNamespace(state=dict(self.build.review), verify=lambda: None)
        progress.save = lambda stage, **values: progress.state.update(stage=stage, **values)
        with patch("app.source_function_plan.page_function_plan", return_value=self.form_plan()):
            first = prepare_source_function_plans(progress, workspace, [])
        self.backend.version += 1
        database.session.commit()
        with patch("app.source_function_plan.page_function_plan") as model:
            second = prepare_source_function_plans(progress, workspace, [])
            model.assert_not_called()
        self.assertNotEqual(first["website_sha256"], second["website_sha256"])
        self.assertEqual(first["pages"], second["pages"])
        self.assertEqual(second["form_backend"]["version"], self.backend.version)
