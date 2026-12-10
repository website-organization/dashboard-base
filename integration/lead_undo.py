from datetime import timedelta

from app.database import database
from app.models import Customer, Job, LeadAssignment, LeadDecision
from integration.lead_fixtures import LeadWorkflowCase


class ActualLeadUndoCases(LeadWorkflowCase):
    def test_mobile_undo_restores_consent_snapshot_cancels_work_and_is_repeatable_once(self):
        response = self.decide(self.first, undoable=True)
        self.assertEqual(response.status_code, 200)
        workflow = response.json["workflow"]
        self.assertEqual(workflow["undo_target_id"], self.first.id)
        response = self.post("/api/leads/undo", {"revision": workflow["revision"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["focus_target_id"], self.first.id)
        self.assertIsNone(response.json["undo_target_id"])
        self.assertEqual((self.first.telephone_status, self.first.email_approved, self.first.consent_at), ("NOT_CALLED", False, None))
        job = database.session.query(Job).one()
        self.assertEqual((job.status, job.last_error), ("CANCELLED", "LEAD_DECISION_REVOKED"))
        self.assertEqual(database.session.query(Customer).count(), 1)
        self.assertEqual(self.post("/api/leads/undo", {"revision": workflow["revision"]}).json, response.json)
        self.assertEqual(database.session.query(LeadDecision).count(), 1)

    def test_desktop_decision_stale_or_changed_contact_cannot_be_undone(self):
        self.assertEqual(self.decide(self.first, "REJECTED").status_code, 200)
        revision = self.workflow()["revision"]
        self.assertEqual(self.post("/api/leads/undo", {"revision": revision}).status_code, 409)
        response = self.decide(self.second, "REJECTED", undoable=True)
        current = response.json["workflow"]["revision"]
        self.assertEqual(self.post("/api/leads/undo", {"revision": revision}).status_code, 409)
        self.second.telephone_status = "UNREACHABLE"
        database.session.commit()
        self.assertEqual(self.post("/api/leads/undo", {"revision": current}).status_code, 409)
        self.assertEqual(self.second.telephone_status, "UNREACHABLE")
        self.assertTrue(all(decision.undone_at is None for decision in database.session.query(LeadDecision)))

    def test_mobile_undo_at_200_open_contacts_releases_only_newest_unused_replacement_assignment(self):
        response = self.decide(self.first, "REJECTED", undoable=True)
        revision = response.json["workflow"]["revision"]
        replacements = [self.target() for _ in range(199)]
        latest = replacements[-1]
        response = self.post("/api/leads/undo", {"revision": revision})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.first.telephone_status, "NOT_CALLED")
        self.assertIsNone(database.session.query(LeadAssignment).filter_by(target_id=latest.id).one_or_none())
        self.assertEqual(latest.telephone_status, "NOT_CALLED")
        owned = database.session.query(LeadAssignment).filter_by(freelancer_id=self.freelancer.id).count()
        self.assertEqual(owned, 200)
        self.assertIsNotNone(database.session.query(LeadAssignment).filter_by(target_id=self.foreign.id).one_or_none())

    def test_mobile_undo_cannot_release_an_older_assignment_when_no_replacement_is_available(self):
        response = self.decide(self.first, "REJECTED", undoable=True)
        revision = response.json["workflow"]["revision"]
        decision = database.session.query(LeadDecision).one()
        for _ in range(199):
            target = self.target()
            assignment = database.session.query(LeadAssignment).filter_by(target_id=target.id).one()
            assignment.assigned_at = decision.created_at - timedelta(seconds=1)
            database.session.commit()
        self.assertEqual(self.post("/api/leads/undo", {"revision": revision}).status_code, 409)
        self.assertEqual(self.first.telephone_status, "REJECTED")
        self.assertIsNone(decision.undone_at)
        self.assertEqual(database.session.query(LeadAssignment).filter_by(freelancer_id=self.freelancer.id).count(), 201)
