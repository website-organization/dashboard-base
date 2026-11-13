from unittest.mock import patch

from app.database import database
from app.models import PortalAcceptance, PortalRequest, UpdateRequest, WebsiteBuild
from app.portal_updates import authorized_portal_update
from app.update_rollback import rollback_portal_update
from app.website_publication import PublicationUnavailable, published_website
from integration.update_rollback_fixtures import UpdateRollbackCase


class ActualUpdateRollbackCases(UpdateRollbackCase):
    def test_rejected_update_restores_actual_git_and_preview_then_accepts_real_customer_reply(self):
        self.assertNotEqual(self.preview.read_bytes(), self.before)
        self.source.git(self.seed, "pull", "--ff-only", "origin", "main")
        other = self.seed / "all_websites/own-foreign/index.html"
        other.parent.mkdir()
        other.write_text("Own unrelated website must remain unchanged")
        self.commit_seed("Own unrelated concurrent publication")
        before_count = int(self.source.git(self.source.remote, "rev-list", "--count", "main"))
        recovery = rollback_portal_update(self.progress.build_id, self.failure)
        self.assertEqual(recovery["state"], "RESTORED")
        self.assertEqual(self.preview.read_bytes(), self.before)
        self.assertEqual(self.remote_content(self.path), self.before.decode().strip())
        self.assertEqual(self.remote_content("all_websites/own-foreign/index.html"), other.read_text())
        self.assertEqual(published_website(self.customer.slug)["commit"], recovery["commit"])
        self.assertNotEqual(recovery["commit"], self.rejected)
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        self.assertEqual((build.status, build.commit_sha), ("WAITING_REPLY", self.rejected))
        self.assertIn("zurückgenommen", self.portal.question)
        self.assertEqual(rollback_portal_update(build.id, self.failure), recovery)
        self.assertEqual(int(self.source.git(self.source.remote, "rev-list", "--count", "main")), before_count + 1)
        csrf = self.login_portal()
        state = self.client.get("/portal/state").json
        self.assertFalse(state["active_request"])
        self.assertEqual(state["requests"][0]["status"], "WAITING_REPLY")
        response = self.client.post(
            "/portal/updates",
            data={"csrf_token": csrf, "request_key": "f" * 32, "prompt": "Bitte Inhalte erreichbar lassen", "reply_to": str(self.portal.id)},
        )
        self.assertEqual(response.status_code, 202)
        reply = database.session.get(PortalRequest, response.json["id"])
        update = database.session.get(UpdateRequest, reply.update_request_id)
        self.assertEqual(authorized_portal_update(update).id, reply.id)
        self.assertEqual(database.session.get(UpdateRequest, self.portal.update_request_id).status, "ANSWERED")

    def test_newer_own_source_is_preserved_and_no_customer_is_told_a_false_rollback(self):
        self.source.git(self.seed, "pull", "--ff-only", "origin", "main")
        (self.seed / self.path).write_text("Own newer customer change")
        self.commit_seed("Own newer website publication")
        current = self.preview.read_bytes()
        with self.assertRaisesRegex(PublicationUnavailable, "zwischenzeitlich"):
            rollback_portal_update(self.progress.build_id, self.failure)
        self.assertEqual(self.remote_content(self.path), "Own newer customer change")
        self.assertEqual(self.preview.read_bytes(), current)
        self.assertIsNone(self.portal.question)

    def test_failed_publish_retains_pending_recovery_without_false_question_and_can_resume(self):
        current = self.preview.read_bytes()
        with (
            patch("app.update_rollback.publish_checked_preview", side_effect=PublicationUnavailable("Own unavailable publisher")),
            self.assertRaises(PublicationUnavailable),
        ):
            rollback_portal_update(self.progress.build_id, self.failure)
        self.assertEqual(self.preview.read_bytes(), current)
        self.assertIsNone(self.portal.question)
        recovery = rollback_portal_update(self.progress.build_id, self.failure)
        self.assertEqual(recovery["state"], "RESTORED")
        self.assertEqual(self.preview.read_bytes(), self.before)
        self.assertIn("zurückgenommen", self.portal.question)

    def test_already_accepted_version_is_never_reverted(self):
        database.session.add(
            PortalAcceptance(customer_id=self.customer.id, build_id=self.progress.build_id, publication={}, artifact={}, content_sha256="a" * 64)
        )
        database.session.commit()
        current = self.preview.read_bytes()
        with self.assertRaisesRegex(PublicationUnavailable, "angenommene"):
            rollback_portal_update(self.progress.build_id, self.failure)
        self.assertEqual(self.preview.read_bytes(), current)
        self.assertIsNone(self.portal.question)
