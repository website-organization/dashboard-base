from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.database import database
from app.hosting_overview import hosting_overview
from app.hosting_warning import evaluate_hosting_warning
from app.models import HostingAlert, HostingSample, Job, SystemMail
from integration.hosting_fixtures import measured_server
from integration.support import IntegrationCase


class ActualHostingWarningCases(IntegrationCase):
    def evaluate(self):
        evaluate_hosting_warning()
        database.session.commit()
        return database.session.get(HostingAlert, 1)

    def rewrite(self, server, change):
        for sample in database.session.query(HostingSample).filter_by(server_id=server.id):
            value = deepcopy(sample.value)
            change(value)
            sample.value = value
        value = deepcopy(server.measurement)
        change(value)
        server.measurement = value
        database.session.commit()

    def test_actual_warning_creates_one_snapshot_mail_and_queue_per_episode(self):
        server = measured_server(cpu=0.7)
        self.assertEqual(hosting_overview([server])["state"], "PREPARE")
        self.assertEqual((self.evaluate().active, self.evaluate().episode), (True, 1))
        mail = database.session.query(SystemMail).one()
        job = database.session.query(Job).one()
        self.assertEqual((mail.business_key, mail.episode, mail.recipient), ("hosting-warning:1", 1, "felix.seidl04@gmail.com"))
        self.assertEqual((job.kind, job.payload, job.status), ("SYSTEM_MAIL", {"notification_id": mail.id}, "PENDING"))
        self.assertEqual(mail.snapshot[0]["website_count"], 500)
        self.assertEqual(mail.snapshot[0]["capacity"]["assessment"]["state"], "PREPARE")
        self.assertIn("keine festen Grenzen", mail.message)
        self.assertIn("CPU-Mittel: 70.0%", mail.message)
        self.assertIsNone(mail.attempted_at)
        original = deepcopy(mail.snapshot)
        self.rewrite(server, lambda value: value.update(website_count=999))
        self.evaluate()
        self.assertEqual(database.session.query(SystemMail).count(), 1)
        self.assertEqual(mail.snapshot, original)

    def test_actual_recovery_rearms_only_after_sustained_reserve_returns(self):
        server = measured_server(cpu=0.7)
        self.evaluate()
        self.rewrite(server, lambda value: value["resource_rates"].update(busy=0.6))
        self.assertEqual(hosting_overview([server])["state"], "AVAILABLE")
        self.assertTrue(self.evaluate().active)
        self.rewrite(server, lambda value: value["resource_rates"].update(busy=0.2))
        self.assertFalse(self.evaluate().active)
        self.rewrite(server, lambda value: value["resource_rates"].update(busy=0.85))
        self.assertEqual(hosting_overview([server])["state"], "EXHAUSTED")
        self.assertEqual(self.evaluate().episode, 2)
        self.assertEqual({mail.business_key for mail in database.session.query(SystemMail)}, {"hosting-warning:1", "hosting-warning:2"})
        self.assertEqual(database.session.query(Job).count(), 2)

    def test_actual_spare_disabled_and_preview_servers_do_not_create_false_purchase_need(self):
        crowded = measured_server(cpu=0.85)
        spare = measured_server(2, cpu=0.2)
        preview = measured_server(3, cpu=0.95, preview=True)
        self.assertFalse(self.evaluate().active)
        spare.active = False
        database.session.commit()
        self.assertEqual(hosting_overview([crowded, spare, preview])["state"], "CLOSED")
        self.assertFalse(self.evaluate().active)
        spare.active = True
        self.rewrite(spare, lambda value: value["resource_rates"].update(busy=0.85))
        self.assertTrue(self.evaluate().active)
        snapshot = database.session.query(SystemMail).one().snapshot
        self.assertEqual({value["id"] for value in snapshot}, {crowded.id, spare.id})
        crowded.active, spare.active = False, False
        database.session.commit()
        self.assertFalse(self.evaluate().active)
        self.assertEqual(database.session.query(SystemMail).count(), 1)

    def test_actual_missing_stale_faulty_and_short_spike_measurements_never_request_purchase(self):
        server = measured_server(cpu=0.2)
        original = deepcopy(server.measurement)
        observed = server.measured_at
        for state in ["UNKNOWN", "FAULT", "BUSY"]:
            with self.subTest(state=state):
                if state == "UNKNOWN":
                    server.measured_at = datetime.now(UTC) - timedelta(seconds=121)
                elif state == "FAULT":
                    server.measured_at = observed
                    self.rewrite(server, lambda value: value["resources"]["origin"].update(status=503))
                else:
                    self.rewrite(server, lambda value: value["resources"]["origin"].update(status=204))
                    last = database.session.query(HostingSample).order_by(HostingSample.observed_at.desc()).first()
                    value = deepcopy(last.value)
                    value["resource_rates"]["busy"] = 0.99
                    last.value = value
                    server.measurement = value
                database.session.commit()
                self.assertEqual(hosting_overview([server])["state"], state)
                self.assertFalse(self.evaluate().active)
                self.assertEqual(database.session.query(SystemMail).count(), 0)
        self.assertEqual(original["website_count"], server.measurement["website_count"])

    def test_actual_warning_and_queue_roll_back_together_without_consuming_episode(self):
        measured_server(cpu=0.85)
        evaluate_hosting_warning()
        self.assertEqual(database.session.query(SystemMail).count(), 1)
        database.session.rollback()
        self.assertIsNone(database.session.get(HostingAlert, 1))
        self.assertEqual(database.session.query(SystemMail).count(), 0)
        self.assertEqual(database.session.query(Job).count(), 0)
        self.assertEqual(self.evaluate().episode, 1)
