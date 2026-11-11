import hashlib
from datetime import UTC, datetime, timedelta
from io import BytesIO

from PIL import Image

from app.database import database
from app.models import Job, PortalRequest, PortalUpload, UpdateRequest
from app.portal_updates import authorized_portal_update
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


def image_content():
    stream = BytesIO()
    Image.new("RGB", (2, 2), "blue").save(stream, format="PNG")
    return stream.getvalue()


class ActualPortalUpdateCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        response = self.client.post("/portal/login", data={"customer_code": self.customer.access_code, "csrf_token": csrf})
        self.assertEqual(response.status_code, 303)
        with self.client.session_transaction() as session:
            self.csrf = session["portal_csrf"]

    def submit(self, prompt="Own isolated change", key="a" * 32, content=None, reply_to=None):
        data = {"prompt": prompt, "request_key": key, "csrf_token": self.csrf}
        if content is not None:
            data["attachments"] = (BytesIO(content), "own.png", "image/png")
        if reply_to is not None:
            data["reply_to"] = str(reply_to)
        return self.client.post("/portal/updates", data=data)

    def test_invalid_prompt_is_rejected_without_partial_records(self):
        for prompt in ["", " \n\t ", "x" * 12001, "before\x00after", "before\x1bafter"]:
            with self.subTest(prompt=repr(prompt[:20])):
                response = self.submit(prompt=prompt)
                self.assertEqual(response.status_code, 400)
                database.session.rollback()
                for model in [PortalRequest, PortalUpload, UpdateRequest, Job]:
                    self.assertEqual(database.session.query(model).count(), 0)

    def test_request_key_rejected_before_any_durable_order(self):
        for key in ["", "a" * 31, "a" * 33, "A" * 32, "g" * 32, "a" * 32 + "\n"]:
            with self.subTest(key=key):
                self.assertEqual(self.submit(key=key).status_code, 400)
                database.session.rollback()
                self.assertEqual(database.session.query(PortalRequest).count(), 0)
                self.assertEqual(database.session.query(Job).count(), 0)

    def test_real_upload_and_idempotency_preserve_original_order(self):
        content = image_content()
        response = self.submit(prompt="  Own isolated change  ", content=content)
        self.assertEqual(response.status_code, 202)
        identifier = response.json["id"]
        self.assertEqual(self.submit(content=content).json["id"], identifier)
        self.assertEqual(database.session.query(Job).count(), 1)
        self.assertEqual(database.session.query(PortalRequest).count(), 1)
        upload = database.session.query(PortalUpload).one()
        self.assertEqual((upload.content, upload.sha256), (content, hashlib.sha256(content).hexdigest()))
        self.assertEqual(self.client.get("/portal/uploads/" + str(upload.id)).data, content)
        self.assertEqual(self.submit(prompt="Changed prompt", content=content).status_code, 409)
        self.assertEqual(self.submit(content=content + b"other").status_code, 409)
        self.assertEqual(self.submit(key="b" * 32).status_code, 409)
        database.session.rollback()
        self.assertEqual(database.session.query(PortalUpload).count(), 1)
        self.assertEqual(database.session.query(Job).count(), 1)
        record = database.session.get(PortalRequest, identifier)
        update = database.session.get(UpdateRequest, record.update_request_id)
        self.assertEqual(authorized_portal_update(update).id, identifier)
        self.assertEqual(update.content, "Own isolated change")

    def test_content_and_attachment_tampering_fail_closed(self):
        self.assertEqual(self.submit(content=image_content()).status_code, 202)
        record = database.session.query(PortalRequest).one()
        update = database.session.get(UpdateRequest, record.update_request_id)
        upload = database.session.query(PortalUpload).one()
        for target, attribute, value in [
            (update, "content", "Changed behind customer"),
            (update, "message_id", "wrong-message"),
            (record, "content_sha256", "0" * 64),
            (record, "prompt", "Changed original prompt"),
            (upload, "content", b"changed-content"),
            (upload, "filename", "changed-name.png"),
            (upload, "content_type", "image/jpeg"),
        ]:
            with self.subTest(attribute=attribute):
                original = getattr(target, attribute)
                try:
                    setattr(target, attribute, value)
                    database.session.flush()
                    with self.assertRaises(ValueError):
                        authorized_portal_update(update)
                finally:
                    setattr(target, attribute, original)
                    database.session.flush()
        self.assertEqual(authorized_portal_update(update).id, record.id)

    def test_reply_merges_attachments_once_and_binds_parent(self):
        self.assertEqual(self.submit(content=image_content()).status_code, 202)
        parent = database.session.query(PortalRequest).one()
        update = database.session.get(UpdateRequest, parent.update_request_id)
        parent.question, update.status = "Which text?", "WAITING_REPLY"
        database.session.commit()
        response = self.submit(prompt="Own answer", key="b" * 32, content=image_content(), reply_to=parent.id)
        self.assertEqual(response.status_code, 202)
        reply = database.session.get(PortalRequest, response.json["id"])
        self.assertEqual(database.session.query(PortalUpload).filter_by(request_id=reply.id).count(), 1)
        reply_update = database.session.get(UpdateRequest, reply.update_request_id)
        self.assertEqual(reply_update.content, "Own isolated change\nRückfrage: Which text?\nAntwort: Own answer")
        self.assertEqual(authorized_portal_update(reply_update).id, reply.id)
        self.assertEqual(database.session.get(UpdateRequest, update.id).status, "ANSWERED")
        self.assertEqual(self.submit(prompt="Own answer", key="b" * 32, reply_to=parent.id).json["id"], reply.id)
        self.assertEqual(self.submit(prompt="Different answer", key="c" * 32, reply_to=parent.id).status_code, 409)
        other = approved_customer(2)
        reply.customer_id = other.id
        database.session.flush()
        with self.assertRaises(ValueError):
            authorized_portal_update(reply_update)

    def test_expired_and_revoked_access_cannot_enqueue_new_order(self):
        self.customer.demo_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        self.assertEqual(self.submit().status_code, 403)
        database.session.rollback()
        self.assertEqual(database.session.query(Job).count(), 0)
        target = self.customer.target_id
        from app.models import Target

        database.session.get(Target, target).email_approved = False
        database.session.commit()
        self.assertEqual(self.submit(key="b" * 32).status_code, 401)
        self.assertEqual(database.session.query(Job).count(), 0)
