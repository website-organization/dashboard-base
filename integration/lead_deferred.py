from app.database import database
from app.models import Customer, Job, LeadAssignment, LeadDecision
from integration.lead_fixtures import LeadWorkflowCase


class DeferredLeadCases(LeadWorkflowCase):
    def test_deferred_lead_stays_owned_is_not_processed_and_can_be_undone(self):
        response = self.decide(self.first, "DEFERRED", undoable=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.first.telephone_status, "DEFERRED")
        self.assertFalse(self.first.email_approved)
        self.assertIsNone(self.first.consent_at)
        self.assertIsNotNone(database.session.query(LeadAssignment).filter_by(target_id=self.first.id).one())
        for model in (Customer, Job):
            self.assertEqual(database.session.query(model).count(), 0)
        records = self.client.get("/api/leads").json
        self.assertEqual([row["id"] for row in records], [self.second.id, self.first.id])
        stats = self.client.get("/api/freelancers/progress").json
        self.assertEqual(stats[0]["processed"], 0)
        response = self.post("/api/leads/undo", {"revision": response.json["workflow"]["revision"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.first.telephone_status, "NOT_CALLED")

    def test_desktop_deferral_persists_and_mobile_repeat_moves_contact_to_end(self):
        response = self.batch([{"target_id": target.id, "status": "DEFERRED"} for target in (self.first, self.second)])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["changed"], 2)
        self.assertEqual(self.decide(self.first, "DEFERRED", undoable=True).status_code, 200)
        records = self.client.get("/api/leads").json
        self.assertEqual([row["id"] for row in records], [self.second.id, self.first.id])
        self.assertEqual(database.session.query(LeadDecision).count(), 3)
        self.assertEqual(self.decide(self.foreign, "DEFERRED").status_code, 404)

    def test_reservation_fills_to_200_and_counts_deferred_contacts(self):
        self.assertEqual(self.decide(self.first, "DEFERRED").status_code, 200)
        for _ in range(201):
            self.target(assigned=False)
        response = self.post("/api/leads/reserve", {})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["reserved"], 198)
        self.assertEqual(len(self.client.get("/api/leads").json), 200)
        self.assertEqual(self.post("/api/leads/reserve", {}).json["reserved"], 0)
        self.assertEqual(self.decide(self.second, "REJECTED").status_code, 200)
        self.assertEqual(self.post("/api/leads/reserve", {}).json["reserved"], 1)
        self.assertEqual(self.decide(self.second, "DEFERRED").status_code, 409)
