from unittest.mock import patch

from flask import g

from app.database import database
from app.hosting_warning import evaluate_hosting_warning
from app.mail_prepare import prepare_draft
from app.models import SystemMail
from app.queue import claim
from app.system_mail import deliver_system_mail, prepare_system_mail
from integration.hosting_fixtures import measured_server
from integration.mail_provider import ControlledGmailProvider
from integration.support import IntegrationCase


class SystemMailCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.server = measured_server(cpu=0.7)
        evaluate_hosting_warning()
        database.session.commit()
        self.delivery = database.session.query(SystemMail).one()
        self.provider = ControlledGmailProvider()
        factory = patch("app.system_mail.GmailClient", return_value=self.provider)
        self.factory = factory.start()
        self.addCleanup(factory.stop)
        self.envelope = claim()
        self.assertEqual(self.envelope["kind"], "SYSTEM_MAIL")
        g.job_envelope = self.envelope
        self.addCleanup(g.pop, "job_envelope", None)
        self.payload = {"notification_id": self.delivery.id}

    def prepare(self):
        prepare_system_mail(self.delivery, self.provider)
        prepare_draft(self.provider, self.delivery)

    def deliver(self):
        deliver_system_mail(self.payload)
