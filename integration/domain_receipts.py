import hashlib
import json
import os
import shutil
from datetime import UTC, datetime

from app.database import database
from app.domain_completion import completed_domain, finish_domain
from app.domain_progress import DomainSuperseded
from app.domain_receipts import DomainReceiptError, deployment_receipt
from app.domain_requests import domain_owner, domain_record, domain_record_text, request_domain_publish
from app.models import AuditLog, WebsiteHealth
from app.website_publication import PublicationUnavailable
from integration.domain_fixtures import ready_domain
from integration.support import IntegrationCase


class ActualDomainReceiptCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)
        self.production = self.directory / "own-hosting" / "production-websites"
        self.production.mkdir(parents=True, mode=0o700)
        shutil.copytree(self.selected.preview.root / self.selected.customer.slug, self.production / self.selected.customer.slug, symlinks=True)
        self.receipts = self.production.parent / "domain-status"
        self.receipts.mkdir(mode=0o700)
        self.application.config.update(WEBSITE_PRODUCTION_STORAGE_DIRECTORY=str(self.production), WEBSITE_DOMAIN_RECEIPT_UID=os.getuid())
        self.owner = domain_owner(self.selected.customer.id)
        self.path = self.receipts / (self.owner + ".json")

    def receipt(self, record=None, **changes):
        record = self.selected.record if record is None else record
        value = {
            "version": 1,
            "owner": self.owner,
            "generation": record["generation"],
            "hostname": record["hostname"],
            "enabled": record["enabled"],
            "server_id": record["server_id"],
            "status": "APPLIED",
            "applied_commit": "c" * 40,
            "record_sha256": hashlib.sha256(domain_record_text(record).encode()).hexdigest(),
            "observed_at": datetime.now(UTC).isoformat(),
            **changes,
        }
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o600)
        return deployment_receipt(self.owner, record)

    def test_actual_receipt_uses_assigned_production_server_and_rejects_foreign_server(self):
        self.assertEqual(self.receipt()["server_id"], self.selected.server.id)
        self.assertIsNone(self.receipt(server_id="server2"))
        with self.assertRaises(DomainReceiptError):
            deployment_receipt(self.owner, {**self.selected.record, "server_id": "server2"})
        self.selected.server.role = "PREVIEW"
        database.session.commit()
        with self.assertRaises(DomainReceiptError):
            deployment_receipt(self.owner, self.selected.record)

    def test_completion_binds_actual_production_files_and_is_idempotent(self):
        selected = self.selected
        receipt = self.receipt()
        result = {"status": "PASSED", "failures": [], "controlled_integration_precondition": True}
        finish_domain(selected.payload, receipt, result)
        self.assertTrue(selected.customer.live)
        self.assertTrue(selected.domain.tls_ready)
        self.assertEqual(selected.domain.publish_state, "LIVE")
        self.assertEqual(selected.domain.active_publication, selected.preview.publication)
        self.assertTrue(completed_domain(selected.customer, selected.domain, selected.domain.publish_request["intent"]))
        finish_domain(selected.payload, receipt, result)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_LIVE").count(), 1)
        health = database.session.query(WebsiteHealth).filter_by(mode="production").one()
        self.assertEqual((health.slug, health.commit_sha, health.release_sequence, health.status), (selected.customer.slug, "a" * 40, 1, "PASSED"))

    def test_failed_health_or_changed_release_rolls_back_live_state_and_receipt(self):
        selected = self.selected
        receipt = self.receipt()
        with self.assertRaises(ValueError):
            finish_domain(selected.payload, receipt, {"status": "FAILED", "failures": ["OWN_TEST_FAILURE"]})
        self.assertFalse(selected.customer.live)
        self.assertFalse(selected.domain.tls_ready)
        self.assertIsNone(selected.domain.publish_receipt)
        metadata = self.production / selected.customer.slug / "releases" / selected.preview.release.name / ".website-release.json"
        value = json.loads(metadata.read_text())
        metadata.write_text(json.dumps({**value, "source_tree": "0" * 40}))
        with self.assertRaises(PublicationUnavailable):
            finish_domain(selected.payload, receipt, {"status": "PASSED", "failures": []})
        self.assertFalse(selected.customer.live)
        self.assertIsNone(selected.domain.active_publication)
        self.assertEqual(database.session.query(WebsiteHealth).filter_by(mode="production").count(), 0)

    def test_payment_revocation_supersedes_old_completion_and_disable_preserves_files(self):
        selected = self.selected
        receipt = self.receipt()
        selected.invoice.status = "PARTIAL"
        database.session.commit()
        with self.assertRaises(DomainSuperseded):
            finish_domain(selected.payload, receipt, {"status": "PASSED", "failures": []})
        self.assertFalse(selected.customer.live)
        self.assertEqual(selected.domain.publish_state, "WAITING_PAYMENT")
        self.assertEqual(selected.domain.publish_generation, selected.payload["generation"] + 1)
        generation = selected.domain.publish_generation
        request_domain_publish(selected.customer, selected.domain)
        database.session.commit()
        self.assertEqual(selected.domain.publish_generation, generation)
        intent = selected.domain.publish_request["intent"]
        record = domain_record(generation, intent)
        disabled_receipt = self.receipt(record)
        index = self.production / selected.customer.slug / "releases" / selected.preview.release.name / "index.html"
        before = index.read_bytes()
        finish_domain({"domain_id": selected.domain.id, "generation": generation}, disabled_receipt)
        self.assertFalse(selected.customer.live)
        self.assertFalse(selected.domain.tls_ready)
        self.assertTrue(completed_domain(selected.customer, selected.domain, intent))
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_DOMAIN_LIVE").count(), 0)
