from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.database import database
from app.demo_access import preview_identity
from app.models import AuditLog, PortalAcceptance
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewConcurrencyCases(IntegrationCase):
    def test_parallel_acceptance_keeps_one_version_and_one_audit(self):
        preview = ready_preview(self)
        identifier, identity, token = preview.customer.id, preview_identity(preview.customer), preview.token
        barrier = Barrier(2)

        def accept():
            with self.application.test_client() as client:
                with client.session_transaction() as session:
                    session.update(portal_customer={"id": identifier, "identity": identity}, portal_csrf="own-parallel-csrf")
                barrier.wait(timeout=10)
                response = client.post("/portal/accept", data={"confirmation_token": token, "confirmed": "true", "csrf_token": "own-parallel-csrf"})
                return response.status_code, response.json.get("id") if response.is_json else None

        database.session.remove()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(accept) for _ in range(2)]
            outcomes = [future.result(timeout=20) for future in futures]
        self.assertIn(200, [status for status, _ in outcomes])
        self.assertTrue(all(status in {200, 409} for status, _ in outcomes))
        self.assertEqual(database.session.query(PortalAcceptance).count(), 1)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="CUSTOMER_PREVIEW_ACCEPTED").count(), 1)
        accepted = database.session.query(PortalAcceptance).one()
        self.assertTrue(all(value == accepted.id for status, value in outcomes if status == 200))
        response = self.client.post("/portal/accept", data={"confirmation_token": token, "confirmed": "true", "csrf_token": preview.csrf})
        self.assertEqual((response.status_code, response.json["id"]), (200, accepted.id))
