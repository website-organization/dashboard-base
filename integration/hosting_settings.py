from app.database import database
from app.models import AuditLog, HostingSample, HostingServer
from integration.hosting_fixtures import measured_server
from integration.inventory_fixtures import InventoryCase


class ActualHostingSettingsCases(InventoryCase):
    def settings(self, address="8.8.8.8", active=False, version=None):
        value = {"ipv4": address, "active": active, "bandwidth_ceiling_bps": None, "bandwidth_source": None}
        return value if version is None else {**value, "version": version}

    def create(self, address="8.8.8.8"):
        response = self.admin_client.post("/api/hosting-servers", json=self.settings(address), headers=self.headers)
        self.assertEqual(response.status_code, 201, response.json)
        return response.json

    def test_actual_hosting_settings_require_admin_private_csrf_and_valid_measured_admission_inputs(self):
        endpoint = "/api/hosting-servers"
        self.assertEqual(self.client.post(endpoint, json=self.settings()).status_code, 401)
        self.assertEqual(self.freelancer_client.post(endpoint, json=self.settings(), headers=self.freelancer_headers).status_code, 403)
        self.assertEqual(self.admin_client.post(endpoint, json=self.settings()).status_code, 403)
        for changes in [
            {"ipv4": "31.70.152.194"},
            {"ipv4": "127.0.0.1"},
            {"ipv4": "not-ip"},
            {"active": 1},
            {"bandwidth_ceiling_bps": 0, "bandwidth_source": "Own"},
            {"bandwidth_ceiling_bps": True, "bandwidth_source": "Own"},
            {"bandwidth_ceiling_bps": 9007199254740992, "bandwidth_source": "Own"},
            {"bandwidth_ceiling_bps": 1, "bandwidth_source": None},
            {"bandwidth_ceiling_bps": 1, "bandwidth_source": "x" * 254},
            {"bandwidth_ceiling_bps": 1, "bandwidth_source": "own\nsource"},
            {"manual_website_limit": 10},
        ]:
            with self.subTest(changes=changes):
                response = self.admin_client.post(endpoint, json={**self.settings(), **changes}, headers=self.headers)
                self.assertEqual(response.status_code, 400, response.json)
                self.assertEqual(database.session.query(HostingServer).count(), 0)
        response = self.admin_client.post(endpoint, json=self.settings(active=True), headers=self.headers)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(database.session.query(HostingServer).count(), 0)
        server = self.create()
        self.assertEqual((server["role"], server["state"], server["capacity"]), ("PRODUCTION", "DISABLED", None))

    def test_actual_hosting_edits_preserve_version_assignments_and_preview_separation_on_conflict(self):
        first, second = self.create(), self.create("1.1.1.1")
        endpoint = "/api/hosting-servers/" + first["id"]
        for payload in [self.settings("9.9.9.9", version=999), self.settings(second["ipv4"], version=1), self.settings(active=True, version=1)]:
            with self.subTest(payload=payload):
                self.assertEqual(self.admin_client.put(endpoint, json=payload, headers=self.headers).status_code, 409)
                self.assertEqual(database.session.get(HostingServer, first["id"]).version, 1)
        customer = self.customer(1)
        customer.hosting_server_id = first["id"]
        preview = HostingServer(id="dashboard", position=3, ipv4="31.70.152.194", role="PREVIEW", active=True)
        database.session.add(preview)
        database.session.commit()
        self.assertEqual(self.admin_client.put(endpoint, json=self.settings("9.9.9.9", version=1), headers=self.headers).status_code, 409)
        self.assertEqual(
            self.admin_client.put("/api/hosting-servers/dashboard", json=self.settings(version=1), headers=self.headers).status_code, 409
        )
        overview = self.get("/api/hosting-servers")
        self.assertEqual(len(overview["items"]), 2)
        assigned = next(item for item in overview["items"] if item["id"] == first["id"])
        self.assertEqual((assigned["assigned_customers"], assigned["live_websites"]), (1, 0))
        self.assertEqual((overview["preview"]["role"], overview["preview"]["ipv4"]), ("PREVIEW", "31.70.152.194"))
        self.assertEqual(database.session.query(AuditLog).filter(AuditLog.action.like("HOSTING_SERVER_%")).count(), 2)

    def test_actual_hosting_address_change_clears_only_own_measurements_before_new_admission(self):
        first, second = measured_server(identifier="server1"), measured_server(index=2, identifier="server2")
        response = self.admin_client.put("/api/hosting-servers/server1", json=self.settings("9.9.9.9", version=1), headers=self.headers)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual((response.json["ipv4"], response.json["state"], response.json["version"]), ("9.9.9.9", "DISABLED", 2))
        self.assertIsNone(first.measurement)
        self.assertIsNone(first.measured_at)
        self.assertEqual(database.session.query(HostingSample).filter_by(server_id=first.id).count(), 0)
        self.assertEqual(database.session.query(HostingSample).filter_by(server_id=second.id).count(), 31)
        self.assertIsNotNone(second.measurement)

    def test_actual_hosting_admission_requires_real_complete_samples_and_stores_documented_bandwidth_boundary(self):
        server = measured_server(identifier="server1")
        server.active, server.ipv4 = False, "8.8.8.8"
        server.measurement = {**server.measurement, "ipv4": server.ipv4}
        for sample in database.session.query(HostingSample):
            sample.value = {**sample.value, "ipv4": server.ipv4}
        database.session.commit()
        value = self.settings(active=True, version=server.version)
        value.update(bandwidth_ceiling_bps=9007199254740991, bandwidth_source="x" * 253)
        response = self.admin_client.put("/api/hosting-servers/server1", json=value, headers=self.headers)
        self.assertEqual(response.status_code, 200, response.json)
        self.assertTrue(response.json["active"])
        self.assertEqual(response.json["version"], 2)
        self.assertEqual(response.json["bandwidth_ceiling_bps"], 9007199254740991)
        self.assertEqual(response.json["measurement"]["website_count"], 500)
        self.assertGreater(response.json["capacity"]["available_bytes"], 0)
