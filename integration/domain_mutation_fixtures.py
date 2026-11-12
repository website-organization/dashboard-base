from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import text, update

from app.database import database
from app.models import Domain
from integration.domain_probe_fixtures import DomainProbeCase


class DomainMutationCase(DomainProbeCase):
    def setUp(self):
        super().setUp()
        self.endpoint = "/api/customers/" + self.selected.customer.access_code + "/domain"
        self.domain_id, self.invoice_id = self.selected.domain.id, self.selected.invoice.id
        self.good_result = {"status": "PASSED", "checked_at": datetime.now(UTC).isoformat(), "failures": [], "checks": []}
        for resolver in self.application.config["WEBSITE_DNS_RESOLVERS"]:
            self.good_result["checks"].append(
                {"resolver": resolver, "available": True, "records": {"A": [self.selected.server.ipv4], "AAAA": [], "verification_found": True}}
            )

    def details(self):
        response = self.client.get(self.endpoint)
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def body(self, **changes):
        value = self.details()
        return {"version": value["version"], "confirmation_token": value["confirmation_token"], **changes}

    def domain(self):
        database.session.expire_all()
        return database.session.get(Domain, self.domain_id)

    def concurrent(self, model, identifier, **values):
        with database.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '2s'"))
            connection.execute(update(model).where(model.id == identifier).values(**values))

    def dns_result(self, passed=True):
        result = deepcopy(self.good_result)
        if not passed:
            result["status"], result["failures"] = "FAILED", ["OWNERSHIP_MISSING"]
            result["checks"][1]["records"]["verification_found"] = False
        return result
