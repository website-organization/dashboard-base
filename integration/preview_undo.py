import time
from copy import deepcopy
from unittest.mock import patch

from flask import g
from sqlalchemy import select

from app.build_progress import build_lock
from app.database import database
from app.models import AuditLog, Domain, PortalRequest, Target, UpdateRequest, WebsiteBuild
from app.preview_undo_state import undo_serializer
from app.queue import claim
from app.update_queue import UpdateUnavailable
from app.website_publication import PublicationUnavailable, published_website
from app.website_updates import update_website
from integration.preview_undo_fixtures import DemoUndoCase


class DemoUndoTests(DemoUndoCase):
    def test_revoked_customer_permission_stops_queued_restore_before_git_changes(self):
        response = self.undo()
        target = database.session.get(Target, self.customer.target_id)
        target.email_approved = False
        database.session.commit()
        with self.assertRaises(UpdateUnavailable):
            self.run_undo(response)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.changed)
        self.assertEqual(published_website(self.customer.slug)["commit"], self.changed)
        self.assertEqual(self.live_entry.read_bytes(), self.before)

    def run_undo(self, response):
        record = database.session.get(PortalRequest, response.json["id"])
        envelope = claim()
        self.assertEqual(envelope["payload"], {"update_request_id": record.update_request_id})
        g.job_envelope = envelope
        with patch("app.website_generation.requested_changes", side_effect=AssertionError("Undo must never call the AI")):
            update_website(envelope["payload"])
        return record

    def test_real_git_preview_restore_idempotence_and_unchanged_live(self):
        original = deepcopy(database.session.get(WebsiteBuild, self.progress.build_id).review)
        response = self.undo()
        self.assertEqual(response.status_code, 202, response.json)
        self.assertEqual(self.undo().json["id"], response.json["id"])
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_PREVIEW_UNDO").count(), 1)
        self.assertEqual(self.client.get("/portal/state").json["undo_token"], None)
        record = self.run_undo(response)
        restored = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == record.update_request_id))
        self.assertEqual(restored.status, "PUSHED")
        self.assertEqual(restored.review["source_tree"], self.base_tree)
        self.assertNotEqual(restored.commit_sha, self.base)
        self.assertEqual((self.storage / self.customer.slug / "current/index.html").read_bytes(), self.before)
        self.assertEqual(self.remote_content(self.path), self.before.decode())
        self.assertEqual(published_website(self.customer.slug)["commit"], restored.commit_sha)
        self.assertEqual(database.session.scalar(select(Domain).where(Domain.customer_id == self.customer.id)).active_publication, self.live)
        self.assertEqual(self.live_entry.read_bytes(), self.before)
        self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).review, original)
        self.assertEqual(self.undo().json["id"], response.json["id"])
        self.assertEqual(database.session.query(UpdateRequest).count(), 2)
        self.assertEqual(database.session.get(UpdateRequest, record.update_request_id).status, "PUSHED")
        update_website({"update_request_id": record.update_request_id})
        self.assertEqual(published_website(self.customer.slug)["commit"], restored.commit_sha)

    def test_confirmation_csrf_ownership_and_action_binding(self):
        self.assertEqual(self.undo(confirmed="false").status_code, 400)
        self.assertEqual(self.undo(csrf="wrong").status_code, 403)
        for token in ["", "broken", "x" * 12001, self.client.get("/portal/state").json["acceptance_token"]]:
            self.assertEqual(self.undo(token=token).status_code, 403)
        selected = undo_serializer().loads(self.token)
        for changes in [{"customer_id": "foreign"}, {"identity": "foreign"}, {"build_id": True}, {"build_id": 2147483648}]:
            self.assertEqual(self.undo(token=undo_serializer().dumps({**selected, **changes})).status_code, 403)
        self.assertEqual(database.session.query(UpdateRequest).count(), 1)

    def test_stale_preview_acceptance_and_concurrent_operations_are_rejected(self):
        with build_lock(self.progress.build_id):
            self.assertEqual(self.undo().status_code, 409)
        self.assertEqual(database.session.query(UpdateRequest).count(), 1)
        state = self.client.get("/portal/state").json
        accepted = self.client.post(
            "/portal/accept", data={"confirmation_token": state["acceptance_token"], "confirmed": "true", "csrf_token": self.csrf}
        )
        self.assertEqual(accepted.status_code, 200, accepted.json)
        self.assertEqual(self.undo().status_code, 409)

    def test_newer_source_cannot_be_overwritten(self):
        response = self.undo()
        self.source.git(self.seed, "pull", "--ff-only", "origin", "main")
        (self.seed / self.path).write_bytes(self.before.replace(b"Before", b"Newer independent change"))
        self.commit_seed("Own concurrent website update")
        with self.assertRaisesRegex(PublicationUnavailable, "zwischenzeitlich"):
            self.run_undo(response)
        self.assertIn("Newer independent change", self.remote_content(self.path))
        self.assertEqual(published_website(self.customer.slug)["commit"], self.changed)
        self.assertEqual(database.session.scalar(select(Domain).where(Domain.customer_id == self.customer.id)).active_publication, self.live)

    def test_expired_token_and_missing_prior_proof_cannot_start_restore(self):
        selected = undo_serializer().loads(self.token)
        with patch("itsdangerous.timed.time.time", return_value=time.time() - 1801):
            expired = undo_serializer().dumps(selected)
        self.assertEqual(self.undo(token=expired).status_code, 403)
        previous = database.session.get(WebsiteBuild, self.previous_id)
        previous.review = {**previous.review, "checks": {}}
        database.session.commit()
        self.assertIsNone(self.client.get("/portal/state").json["undo_token"])
        self.assertEqual(self.undo().status_code, 409)
        self.assertEqual(database.session.query(UpdateRequest).count(), 1)

    def test_unproven_previous_tree_cannot_be_published(self):
        response = self.undo()
        previous = database.session.get(WebsiteBuild, self.previous_id)
        previous.review = {**previous.review, "source_tree": "f" * 40}
        database.session.commit()
        with self.assertRaises(UpdateUnavailable):
            self.run_undo(response)
        self.assertEqual(published_website(self.customer.slug)["commit"], self.changed)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.changed)
        self.assertEqual(database.session.scalar(select(Domain).where(Domain.customer_id == self.customer.id)).active_publication, self.live)
