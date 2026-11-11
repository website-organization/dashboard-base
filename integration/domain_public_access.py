from copy import deepcopy

from app.database import database
from integration.domain_probe_fixtures import DomainProbeCase


class ActualPublicDomainAccessCases(DomainProbeCase):
    def activate(self):
        selected = self.selected
        selected.customer.live, selected.domain.tls_ready = True, True
        selected.domain.active_publication = deepcopy(selected.preview.publication)
        database.session.commit()

    def test_actual_public_route_remains_public_after_activation_without_using_foreign_release_headers(self):
        self.activate()
        for header in ["", "Basic invalid", "Bearer own-invalid"]:
            with self.subTest(header=header):
                response = self.authorization(Authorization=header)
                self.assertEqual(response.status_code, 204)
                self.assertEqual(response.headers["X-Website-Release"], self.selected.preview.release.name)
        old_asset = "/_releases/000000000000-" + "b" * 40 + "/own.png"
        self.assertEqual(self.authorization(Authorization="", **{"X-Website-Uri": old_asset}).status_code, 204)
        self.assertEqual(self.authorization(Authorization="", **{"X-Website-Slug": "foreign-slug"}).status_code, 403)

    def test_actual_public_route_denies_revoked_payment_dns_tls_or_current_intent_without_changing_files(self):
        self.activate()
        selected = self.selected
        index = self.production / selected.customer.slug / "releases" / selected.preview.release.name / "index.html"
        before = index.read_bytes()
        request = deepcopy(selected.domain.publish_request)
        for row, field, value in [
            (selected.customer, "live", False),
            (selected.domain, "tls_ready", False),
            (selected.domain, "dns_ready", False),
            (selected.invoice, "status", "PARTIAL"),
            (selected.domain, "publish_request", {**request, "intent": {**request["intent"], "enabled": False}}),
            (selected.domain, "publish_request", {**request, "intent": {**request["intent"], "hostname": "other.example.org"}}),
        ]:
            original = getattr(row, field)
            setattr(row, field, value)
            database.session.commit()
            with self.subTest(field=field):
                self.assertEqual(self.authorization(Authorization="").status_code, 403)
                self.assertEqual(index.read_bytes(), before)
            setattr(row, field, original)
            database.session.commit()
