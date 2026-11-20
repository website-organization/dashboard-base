from copy import deepcopy
from unittest.mock import patch

from app.database import database
from app.models import Job, WebsitePresentationView
from app.presentation_received import attest_presentation_results
from integration.fixtures import actors
from integration.presentation_fixture import presentation_assessment, presentation_fixture
from integration.support import IntegrationCase


class PresentationEvidenceCases(IntegrationCase):
    def setUp(self):
        presentation_fixture(self)
        with patch("app.presentation_assessment.assess_source_functions", return_value=presentation_assessment()):
            attest_presentation_results(deepcopy(self.proof), self.current, self.build, self.page, self.checked)
        self.job = Job(kind="BUILD", payload={"build_id": self.build.id}, deduplication_key="own-presentation-evidence")
        database.session.add(self.job)
        database.session.commit()
        admin, freelancer = actors()
        self.admin, self.freelancer = self.application.test_client(), self.application.test_client()
        for client, user, password in [
            (self.admin, admin, "Own-Integration-Password!"),
            (self.freelancer, freelancer, "Own-Freelancer-Password!"),
        ]:
            self.assertEqual(client.post("/api/login", json={"username": user.username, "password": password}).status_code, 200)
        self.path = f"/api/jobs/{self.job.id}/originals/0/presentations"

    def test_target_captures_are_admin_only_owned_paginated_images_without_an_implied_quality_approval(self):
        row = database.session.query(WebsitePresentationView).first()
        image_path = self.path + "/" + row.capture_sha256 + ".jpg"
        for path in [self.path, image_path]:
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.freelancer.get(path).status_code, 403)
        response = self.admin.get(self.path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json["total"], len(response.json["items"])), (4, 4))
        self.assertTrue(all(item["current_version"] and "status" not in item for item in response.json["items"]))
        image = self.admin.get(image_path)
        self.assertEqual(image.data, row.screenshot)
        self.assertEqual(image.mimetype, "image/jpeg")
        self.assertEqual(image.headers["Cache-Control"], "no-store")
        self.assertEqual(self.admin.get(self.path + "?page=2").json["items"], [])
        self.assertEqual(self.admin.get(self.path + "?page_size=100").status_code, 400)

    def test_new_publication_keeps_previous_capture_history_explicitly_distinct_from_current_version(self):
        identity = {**self.build.review["function_execution"]["identity"], "sequence": 2}
        self.build.review = {**self.build.review, "function_execution": {"identity": identity}}
        database.session.commit()
        with patch("app.presentation_assessment.assess_source_functions", return_value=presentation_assessment()):
            attest_presentation_results(deepcopy(self.proof), self.current, self.build, self.page, self.checked)
        response = self.admin.get(self.path)
        self.assertEqual(response.json["total"], 8)
        self.assertEqual(sum(item["current_version"] for item in response.json["items"]), 4)
        self.assertEqual({item["sequence"] for item in response.json["items"]}, {1, 2})

    def test_missing_foreign_or_changed_capture_cannot_be_served_as_a_saved_target_image(self):
        row = database.session.query(WebsitePresentationView).first()
        image = self.path + "/" + row.capture_sha256 + ".jpg"
        self.assertEqual(self.admin.get(self.path.replace("/0/", "/1/")).status_code, 404)
        self.assertEqual(self.admin.get(image.replace("/0/", "/1/")).status_code, 404)
        self.assertEqual(self.admin.get(self.path + "/" + "f" * 64 + ".jpg").status_code, 404)
        original = row.screenshot
        row.screenshot = b"changed"
        database.session.commit()
        self.assertEqual(self.admin.get(image).status_code, 409)
        row.screenshot = original
        row.proof = {**row.proof, "path": "foreign.html"}
        database.session.commit()
        self.assertEqual(self.admin.get(image).status_code, 409)
        self.assertEqual(self.admin.get(self.path).status_code, 409)
