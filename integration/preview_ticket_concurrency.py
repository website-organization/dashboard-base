from app.database import database
from app.models import PreviewTicket
from app.preview_address import preview_hostname
from app.preview_handoff import issue_ticket
from integration.concurrent_requests import simultaneous_requests
from integration.preview_fixtures import ready_preview
from integration.support import IntegrationCase


class ActualPreviewTicketConcurrencyCases(IntegrationCase):
    def test_parallel_redemption_allows_exactly_one_cookie_and_rejects_all_replays(self):
        preview = ready_preview(self)
        token = issue_ticket(preview.customer)
        slug = preview.customer.slug
        host = preview_hostname(slug)

        def redeem():
            with self.application.test_client() as client:
                response = client.get("/preview/enter", base_url="https://" + host, query_string={"ticket": token}, headers={"X-Website-Slug": slug})
                cookie = client.get_cookie("website_preview", domain=host)
                access = client.get("/api/website/authorize", base_url="https://" + host, headers={"X-Website-Slug": slug})
                return response.status_code, cookie, access.status_code

        outcomes = simultaneous_requests(self, "preview_tickets", [redeem, redeem])
        self.assertEqual(sorted(status for status, _, _ in outcomes), [303, 403])
        for status, cookie, access in outcomes:
            with self.subTest(status=status):
                if status == 303:
                    self.assertIsNotNone(cookie)
                    self.assertTrue(cookie.secure)
                    self.assertEqual(cookie.same_site, "Strict")
                    self.assertEqual(access, 204)
                else:
                    self.assertIsNone(cookie)
                    self.assertEqual(access, 401)
        self.assertEqual(database.session.query(PreviewTicket).count(), 0)
        for _ in range(2):
            self.assertEqual(redeem(), (403, None, 401))
