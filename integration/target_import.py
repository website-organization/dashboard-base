from io import BytesIO

from app.database import database
from app.models import AuditLog, Job, Target
from integration.fixtures import actors
from integration.support import IntegrationCase


class ActualTargetImportCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.admin, self.freelancer = actors()
        login = self.client.post("/api/login", json={"username": self.admin.username, "password": "Own-Integration-Password!"})
        self.csrf = login.json["csrf_token"]

    def upload(self, content, client=None, csrf=None):
        return (client or self.client).post(
            "/api/targets/import",
            data={"file": (BytesIO(content), "own-targets.csv")},
            headers={"X-CSRF-Token": csrf if csrf is not None else self.csrf},
        )

    def test_actual_csv_import_accepts_bom_reordered_columns_quoted_unicode_and_newlines(self):
        content = (
            '\ufeffemail,phone number,contact person,url\r\nown@example.invalid,+49000,"Müller,\nEigener Kontakt",https://own.example.invalid\r\n'
        )
        response = self.upload(content.encode())
        self.assertEqual((response.status_code, response.json), (201, {"imported": 1}))
        target = database.session.query(Target).one()
        self.assertEqual((target.contact_person, target.email, target.phone_number), ("Müller,\nEigener Kontakt", "own@example.invalid", "+49000"))
        self.assertEqual(target.url, "https://own.example.invalid")
        audit = database.session.query(AuditLog).one()
        self.assertEqual((audit.actor_id, audit.action, audit.entity), (self.admin.id, "IMPORT_TARGETS", "1"))
        self.assertEqual(database.session.query(Job).count(), 0)

    def test_actual_empty_header_only_file_has_explicit_zero_result(self):
        response = self.upload(b"url,contact person,email,phone number\n")
        self.assertEqual((response.status_code, response.json), (201, {"imported": 0}))
        self.assertEqual(database.session.query(Target).count(), 0)
        self.assertEqual(database.session.query(AuditLog).one().entity, "0")

    def test_actual_invalid_csv_encoding_header_and_late_rows_never_partially_import(self):
        header = b"url,contact person,email,phone number\n"
        valid = b"https://own.example.invalid,Own,own@example.invalid,000\n"
        for content in [
            b"",
            b"\xff",
            b"url,contact person,email,email\n",
            b"url,contact person,email\n",
            header + valid + b"late,missing,field\n",
            header + valid + b"too,many,own,fields,here\n",
            header + valid + b'"unterminated,quote\n',
        ]:
            with self.subTest(content=content):
                self.assertEqual(self.upload(content).status_code, 400)
                self.assertEqual(database.session.query(Target).count(), 0)
                self.assertEqual(database.session.query(AuditLog).count(), 0)
                self.assertEqual(database.session.query(Job).count(), 0)

    def test_actual_import_requires_file_admin_role_and_current_csrf(self):
        content = b"url,contact person,email,phone number\nhttps://own.example.invalid,Own,own@example.invalid,000\n"
        self.assertEqual(self.client.post("/api/targets/import", headers={"X-CSRF-Token": self.csrf}).status_code, 400)
        for csrf in ["", "wrong", "é"]:
            with self.subTest(csrf=csrf):
                self.assertEqual(self.upload(content, csrf=csrf).status_code, 403)
        anonymous = self.application.test_client()
        self.assertEqual(self.upload(content, client=anonymous).status_code, 401)
        login = anonymous.post("/api/login", json={"username": self.freelancer.username, "password": "Own-Freelancer-Password!"})
        self.assertEqual(self.upload(content, client=anonymous, csrf=login.json["csrf_token"]).status_code, 403)
        self.assertEqual(database.session.query(Target).count(), 0)
        self.assertEqual(database.session.query(AuditLog).count(), 0)
