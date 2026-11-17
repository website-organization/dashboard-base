from datetime import UTC, datetime

from app.database import database
from app.interactive_definition import interactive_control
from app.models import AuditLog, Job, UpdateRequest, WebsiteBuild
from app.portal_updates import submit_portal_update
from app.preview_requirements import manual_checks
from integration.interactive_browser_fixtures import InteractiveBrowserCase


class InteractiveReplyCase(InteractiveBrowserCase):
    def setUp(self):
        super().setUp()
        self.portal = submit_portal_update(self.customer, "mach die website unscrollable", "c" * 32, [])
        self.update = database.session.get(UpdateRequest, self.portal.update_request_id)
        self.build.review = {"manual_approval": {"approved_at": datetime.now(UTC).isoformat(), "checks": dict.fromkeys(manual_checks, True)}}
        self.build = WebsiteBuild(customer_id=self.customer.id, update_request_id=self.update.id, status="PUSHED", commit_sha="b" * 40)
        database.session.add(self.build)
        self.case.stage = "UPDATED_BUILD"
        self.case.report = {**self.case.report, "update_request_id": self.update.id}
        for job in database.session.query(Job).filter(Job.kind.in_(["BUILD", "UPDATE"])):
            job.status = "DONE"
        database.session.commit()

    def question(self):
        self.portal.question, self.update.status, self.build.status = "Was soll sichtbar bleiben?", "WAITING_REPLY", "WAITING_REPLY"
        database.session.commit()

    def admin_question(self, stage="ADMIN_REVIEW"):
        self.case.stage = stage
        database.session.add(AuditLog(action="REQUEST_ADMIN_DEMO_CHANGE", entity=str(self.portal.id)))
        self.question()

    def submit_answer(self, key="d" * 32):
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        self.assertEqual(self.client.post("/portal/login", data={"customer_code": self.customer.access_code, "csrf_token": csrf}).status_code, 303)
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post(
            "/portal/updates",
            data={"csrf_token": csrf, "request_key": key, "prompt": "Alle Inhalte erreichbar lassen", "reply_to": str(self.portal.id)},
        )
        self.assertEqual(response.status_code, 202)
        return response.json["id"]

    def control(self):
        database.session.expire_all()
        return interactive_control(self.run.report)
