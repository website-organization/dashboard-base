from app.database import database
from app.models import AuditLog, Customer, Job, LeadDecision, WebsiteBuild
from integration.lead_fixtures import LeadWorkflowCase


class ActualLeadDecisionCases(LeadWorkflowCase):
    def test_desktop_batch_is_sorted_atomic_and_repetition_does_not_create_more_work(self):
        changes = [
            {"target_id": self.second.id, "status": "REJECTED"},
            {"target_id": self.first.id, "status": "EMAIL_APPROVED", "consent": True},
        ]
        response = self.batch(changes)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["changed"], 2)
        decisions = database.session.query(LeadDecision).order_by(LeadDecision.id).all()
        self.assertEqual([decision.target_id for decision in decisions], [self.first.id, self.second.id])
        self.assertTrue(self.first.email_approved)
        self.assertIsNotNone(self.first.consent_at)
        self.assertFalse(self.second.email_approved)
        self.assertEqual(response.json["workflow"], {"revision": decisions[-1].id * 2, "undo_target_id": None, "focus_target_id": None})
        before = self.first.consent_at
        self.assertEqual(self.batch(changes).json["changed"], 0)
        self.assertEqual(self.first.consent_at, before)
        self.assertEqual(database.session.query(Customer).count(), 1)
        self.assertEqual(database.session.query(WebsiteBuild).count(), 1)
        jobs = database.session.query(Job).all()
        self.assertEqual([(job.kind, job.status) for job in jobs], [("BUILD", "PENDING")])
        self.assertEqual(database.session.query(LeadDecision).count(), 2)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="LEAD_STATUS").count(), 2)

    def test_invalid_later_consent_or_foreign_target_rolls_back_earlier_changes_and_enqueued_build(self):
        for second, expected in [
            ({"target_id": self.second.id, "status": "EMAIL_APPROVED", "consent": "true"}, 400),
            ({"target_id": self.foreign.id, "status": "REJECTED"}, 404),
        ]:
            response = self.batch([{"target_id": self.first.id, "status": "EMAIL_APPROVED", "consent": True}, second])
            with self.subTest(second=second):
                self.assertEqual(response.status_code, expected)
                database.session.expire_all()
                self.assertFalse(self.first.email_approved)
                self.assertIsNone(self.first.consent_at)
                self.assertEqual(self.first.telephone_status, "NOT_CALLED")
                for model in [Customer, WebsiteBuild, Job, LeadDecision]:
                    self.assertEqual(database.session.query(model).count(), 0)
                self.assertEqual(database.session.query(AuditLog).filter_by(action="LEAD_STATUS").count(), 0)

    def test_stale_revision_invalid_types_and_duplicate_contacts_cannot_overwrite_current_state(self):
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        original = self.workflow()
        change = {"target_id": self.second.id, "status": "REJECTED"}
        for revision in [None, True, 0, -1, "2"]:
            response = self.post("/api/leads/decisions", {"revision": revision, "changes": [change]})
            with self.subTest(revision=revision):
                self.assertEqual(response.status_code, 409)
                self.assertEqual(self.workflow(), original)
        for changes in [[], None, [change, change], [{**change, "target_id": True}], [{**change, "extra": True}], [change] * 1001]:
            response = self.post("/api/leads/decisions", {"revision": original["revision"], "changes": changes})
            with self.subTest(changes_type=type(changes).__name__, count=len(changes) if isinstance(changes, list) else None):
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.second.telephone_status, "NOT_CALLED")
        self.assertEqual(database.session.query(LeadDecision).count(), 1)

    def test_lead_views_and_mutations_are_role_and_assignment_scoped_without_customer_access_codes(self):
        self.assertEqual(self.decide(self.first).status_code, 200)
        leads = self.client.get("/api/leads").json
        self.assertEqual({lead["id"] for lead in leads}, {self.first.id, self.second.id})
        self.assertTrue(all(lead["customer_id"] is None for lead in leads))
        self.assertEqual(self.decide(self.foreign, "REJECTED").status_code, 404)
        anonymous = self.application.test_client()
        self.assertEqual(anonymous.get("/api/leads/workflow").status_code, 401)
        self.assertEqual(anonymous.post("/api/leads/decisions", json={"changes": [], "revision": 0}).status_code, 401)
        admin = self.application.test_client()
        login = admin.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.assertEqual(login.status_code, 200)
        response = admin.post("/api/leads/decisions", json={"changes": [], "revision": 0}, headers={"X-CSRF-Token": login.json["csrf_token"]})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(database.session.query(Customer).count(), 1)

    def test_single_decision_rejects_invalid_status_consent_and_undo_types_before_any_mutation(self):
        base = {"status": "EMAIL_APPROVED", "consent": True, "undoable": False, "revision": 0}
        changes = [
            {"status": None},
            {"status": []},
            {"status": "UNKNOWN"},
            {"consent": False},
            {"consent": "true"},
            {"consent": 1},
            {"undoable": "yes"},
            {"undoable": 1},
            {"extra": True},
        ]
        bodies = [{**base, **change} for change in changes] + [{key: value for key, value in base.items() if key != "consent"}]
        for body in bodies:
            with self.subTest(body=body):
                self.assertEqual(self.post(f"/api/leads/{self.first.id}/status", body).status_code, 400)
                self.assertEqual((self.first.telephone_status, self.first.email_approved), ("NOT_CALLED", False))
                for model in [Customer, WebsiteBuild, Job, LeadDecision]:
                    self.assertEqual(database.session.query(model).count(), 0)

    def test_desktop_can_clear_a_saved_deferred_choice_without_creating_customer_work(self):
        self.assertEqual(self.decide(self.first, "DEFERRED").status_code, 200)
        response = self.batch([{"target_id": self.first.id, "status": "NOT_CALLED", "consent": False}])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["changed"], 1)
        database.session.refresh(self.first)
        self.assertEqual(self.first.telephone_status, "NOT_CALLED")
        self.assertFalse(self.first.email_approved)
        self.assertIsNone(self.first.consent_at)
        for model in (Customer, WebsiteBuild, Job):
            self.assertEqual(database.session.query(model).count(), 0)
        self.assertEqual(self.batch([{"target_id": self.first.id, "status": "NOT_CALLED"}]).json["changed"], 0)
