import json

from werkzeug.exceptions import Conflict

from app.database import database
from app.e2e_sequence_state import begin_sequence
from app.models import AuditLog, Job
from integration.e2e_sequence_fixtures import E2ESequenceCase


class ActualE2ESequenceApiCases(E2ESequenceCase):
    def test_catalog_keeps_last_completed_result_separate_from_active_run_and_reports_prerequisites(self):
        old = self.lead(1)
        self.lead(2, "RUNNING")
        response = self.admin_client.get("/api/e2e-tests/catalog")
        self.assertEqual(response.status_code, 200)
        catalog = {row["id"]: row for row in response.json["tests"]}
        self.assertEqual(set(catalog), {"lead-flow", "website-flow", "website-preview-flow", "website-update-flow"})
        self.assertEqual(catalog["lead-flow"]["last_run"]["id"], "lead-" + str(old.id))
        self.assertIsNone(catalog["website-flow"]["last_run"])
        for row in catalog.values():
            self.assertTrue(row["ready"] and row["steps"] and row["description"] and row["group_name"])
        (self.directory / "responses" / ".ready").unlink()
        self.assertTrue(all(not row["ready"] and row["unavailable_reason"] for row in self.admin_client.get("/api/e2e-tests/catalog").json["tests"]))

    def test_invalid_selection_fields_and_missing_csrf_never_create_parent_or_audit(self):
        body = {"confirmed": True, "request_key": "a" * 32, "test_ids": ["lead-flow"]}
        invalid = [None, [], "text", {}, {**body, "confirmed": 1}, {**body, "confirmed": False}, {**body, "extra": 1}]
        invalid += [{**body, "request_key": value} for value in [None, 1, "a" * 31, "a" * 33, "A" * 32]]
        invalid += [
            {**body, "test_ids": value}
            for value in [None, "lead-flow", [], [True], ["unknown"], ["lead-flow", "lead-flow"], ["lead-flow", "website-flow", "lead-flow"]]
        ]
        for value in invalid:
            with self.subTest(value=value):
                response = self.admin_client.post(
                    "/api/e2e-tests/sequences", data=json.dumps(value), content_type="application/json", headers=self.headers
                )
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.admin_client.post("/api/e2e-tests/sequences", json=body).status_code, 403)
        self.assertEqual(database.session.query(Job).count(), 0)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="E2E_SEQUENCE_REQUESTED").count(), 0)

    def test_exact_replay_is_idempotent_but_different_order_or_actor_cannot_reuse_key(self):
        parent = self.begin()
        duplicate = self.begin()
        self.assertEqual(parent.id, duplicate.id)
        body = {"confirmed": True, "request_key": "e" * 32, "test_ids": ["website-flow", "lead-flow"]}
        self.assertEqual(self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers).status_code, 409)
        body["test_ids"].reverse()
        with self.assertRaises(Conflict):
            begin_sequence(body, self.freelancer.id)
        database.session.rollback()
        self.assertEqual(database.session.query(Job).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="E2E_SEQUENCE_REQUESTED").count(), 1)

    def test_prerequisites_reject_new_start_but_do_not_break_replay_of_already_accepted_selection(self):
        body = {"confirmed": True, "request_key": "a" * 32, "test_ids": ["lead-flow"]}
        (self.directory / "responses" / ".ready").unlink()
        self.assertEqual(self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers).status_code, 503)
        self.assertEqual(database.session.query(Job).count(), 0)
        self.ready()
        first = self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers)
        (self.directory / "responses" / ".ready").unlink()
        again = self.admin_client.post("/api/e2e-tests/sequences", json=body, headers=self.headers)
        self.assertEqual((first.status_code, again.status_code, first.json["id"]), (202, 202, again.json["id"]))

    def test_selection_history_pages_preserve_all_records_and_unknown_ids_do_not_mutate(self):
        for index in range(25):
            self.begin(["lead-flow"], f"{index:032x}")
        pages = [self.admin_client.get("/api/e2e-tests/sequences", query_string={"page": page}).json for page in [1, 2, 3]]
        self.assertEqual((pages[0]["total"], len(pages[0]["active"]), len(pages[2]["items"])), (25, 25, 5))
        self.assertEqual(len({row["id"] for page in pages for row in page["items"]}), 25)
        for identifier in [0, 2147483648, 2147483647]:
            with self.subTest(identifier=identifier):
                route = "/api/e2e-tests/sequences/" + str(identifier)
                self.assertEqual(self.admin_client.get(route).status_code, 404)
                self.assertEqual(self.admin_client.post(route + "/cancel", json={"confirmed": True}, headers=self.headers).status_code, 404)
        self.assertEqual(self.admin_client.get("/api/e2e-tests/sequences", query_string={"page_size": 30}).status_code, 400)

    def test_selection_read_start_and_cancel_require_actual_admin_and_confirmation(self):
        parent = self.begin(["lead-flow"])
        for path in ["/api/e2e-tests/catalog", "/api/e2e-tests/sequences", f"/api/e2e-tests/sequences/{parent.id}"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)
                self.assertEqual(self.freelancer_client.get(path).status_code, 403)
                self.assertEqual(self.admin_client.get(path).status_code, 200)
        csrf = self.freelancer_client.get("/api/session").json["csrf_token"]
        body = {"confirmed": True, "test_ids": ["lead-flow"], "request_key": "f" * 32}
        self.assertEqual(self.client.post("/api/e2e-tests/sequences", json=body).status_code, 401)
        self.assertEqual(self.freelancer_client.post("/api/e2e-tests/sequences", json=body, headers={"X-CSRF-Token": csrf}).status_code, 403)
        route = f"/api/e2e-tests/sequences/{parent.id}/cancel"
        self.assertEqual(self.admin_client.post(route, json={"confirmed": False}, headers=self.headers).status_code, 400)
        self.assertEqual(self.freelancer_client.post(route, json={"confirmed": True}, headers={"X-CSRF-Token": csrf}).status_code, 403)
        self.assertFalse(self.record(parent.id).payload.get("cancel_requested"))
