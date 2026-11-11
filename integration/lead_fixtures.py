from app.database import database
from app.models import LeadAssignment, Target, User
from app.security import encrypt_password
from integration.fixtures import actors
from integration.support import IntegrationCase


class LeadWorkflowCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        ciphertext, nonce, tag = encrypt_password("own-other-freelancer", "Own-Other-Freelancer!")
        self.other = User(
            username="own-other-freelancer",
            role="FREELANCER",
            password_ciphertext=ciphertext,
            password_nonce=nonce,
            password_tag=tag,
        )
        database.session.add(self.other)
        database.session.commit()
        self.first, self.second = self.target(), self.target()
        self.foreign = self.target(freelancer=self.other)
        login = self.client.post("/api/login", json={"username": self.freelancer.username, "password": "Own-Freelancer-Password!"})
        self.assertEqual(login.status_code, 200)
        self.csrf = login.json["csrf_token"]

    def target(self, freelancer=None, assigned=True):
        target = Target(url="https://example.org/own", contact_person="Own isolated lead", email="own@example.invalid", phone_number="")
        database.session.add(target)
        database.session.flush()
        if assigned:
            database.session.add(LeadAssignment(target_id=target.id, freelancer_id=(freelancer or self.freelancer).id))
        database.session.commit()
        return target

    def workflow(self):
        response = self.client.get("/api/leads/workflow")
        self.assertEqual(response.status_code, 200)
        return response.json

    def post(self, path, body):
        return self.client.post(path, json=body, headers={"X-CSRF-Token": self.csrf})

    def decide(self, target, status="EMAIL_APPROVED", undoable=False):
        body = {"status": status, "revision": self.workflow()["revision"], "undoable": undoable}
        if status == "EMAIL_APPROVED":
            body["consent"] = True
        return self.post(f"/api/leads/{target.id}/status", body)

    def batch(self, changes):
        return self.post("/api/leads/decisions", {"changes": changes, "revision": self.workflow()["revision"]})
