import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.build_artifact_records import artifact_records, persist_artifact_record, required_artifact, save_artifact_record
from app.database import database
from app.models import WebsiteBuild
from app.original_catalogue_items import OriginalCatalogue
from app.original_catalogue_resources import catalogue_archived_responses
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_function_inventory import inventory_digest
from app.source_resource_storage import store_original_resource
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class OriginalArchiveEvidenceCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.url = "https://archive.example.invalid/"
        html = (
            b'<html><head><title>Original</title><link rel="stylesheet" href="/style.css"></head>'
            b'<body><a href="/undefined/">archive.example.invalid</a></body></html>'
        )
        page = {**source_page(html.decode(), self.url), "aliases": [], "document_sha256": hashlib.sha256(html).hexdigest()}
        page["media"].append({"url": self.url + "style.css", "kind": "stylesheet"})
        self.source = {"source_url": self.url, "pages": [page], "unavailable_pages": [{"url": self.url + "undefined/", "status": 404}]}
        archive = self.directory / "originals"
        archive.mkdir(mode=0o700)
        configure_source_capture(archive)
        capture_source_response(self.url, self.url, "text/html", html)
        capture_source_response(self.url + "style.css", self.url + "style.css", "text/css", b"body{color:black}")
        snapshot = store_source_snapshot(self.build.id, self.source, archive)
        self.review = {"source": self.source, "original_snapshot": snapshot}
        self.digest = inventory_digest(self.source)

    def catalogue(self):
        catalogue = OriginalCatalogue()
        catalogue.source_inventory(self.source)
        catalogue.source_page(self.source["pages"][0], 0)
        return catalogue

    def additional_response(self):
        content = b"additional body " * 100
        identity = {"url": self.url + "later.txt", "final_url": self.url + "later.txt", "sha256": hashlib.sha256(content).hexdigest()}
        entry = {**identity, "key": inventory_digest(identity), "bytes": len(content), "content_type": "text/plain"}
        store_original_resource(self.build.id, self.digest, entry, content)
        database.session.commit()

    def test_actual_initial_membership_expansion_hash_checks_and_broken_link_owners_are_explicit(self):
        self.additional_response()
        catalogue = self.catalogue()
        catalogue_archived_responses(catalogue, self.review, self.build.id, self.digest)
        proof = next(item["source"] for item in catalogue.items.values() if item["kind"] == "ARCHIVE_INTEGRITY")
        self.assertEqual((proof["initial_response_count"], proof["verified_response_count"]), (2, 3))
        self.assertTrue(proof["all_initial_responses_preserved"])
        self.assertEqual(len(proof["assignments"]), 3)
        assigned = {entry["id"]: entry["owner_pages"] for entry in proof["assignments"]}
        for item in catalogue.items.values():
            if item["kind"] == "ARCHIVED_RESPONSE" and item["source"]["url"] in {self.url, self.url + "style.css"}:
                self.assertEqual(assigned[item["id"]], [0])
        self.assertEqual(len(proof["unassigned_response_positions"]), 1)
        missing = proof["unavailable_document_references"][0]
        reference = next(entry for entry in missing["references"] if entry["kind"] == "LINK")
        self.assertEqual(reference["owner_pages"], [0])
        self.assertEqual(reference["source"]["url"], self.url + "undefined/")

    def test_replacing_an_initial_response_with_more_other_bytes_cannot_hide_lost_membership(self):
        original = required_artifact("resources", self.build.id, url=self.url + "style.css")
        database.session.delete(original)
        database.session.commit()
        self.additional_response()
        self.assertEqual(len(artifact_records("resources", None)), self.review["original_snapshot"]["resources"])
        with self.assertRaisesRegex(ValueError, "fehlende oder veränderte ursprüngliche Antworten"):
            catalogue_archived_responses(self.catalogue(), self.review, self.build.id, self.digest)

    def test_changed_sql_bytes_and_legacy_membership_cannot_receive_an_integrity_receipt(self):
        row = required_artifact("resources", self.build.id, url=self.url + "style.css")
        row.content = b"changed response"
        persist_artifact_record(row)
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Antwortbytes"):
            catalogue_archived_responses(self.catalogue(), self.review, self.build.id, self.digest)
        legacy = {
            **self.review,
            "original_snapshot": {key: value for key, value in self.review["original_snapshot"].items() if key != "resource_keys"},
        }
        with self.assertRaisesRegex(ValueError, "genaue Antwortzuordnung"):
            catalogue_archived_responses(self.catalogue(), legacy, self.build.id, self.digest)

    def test_observed_resource_ownership_requires_the_current_source_and_exact_archived_response_hash(self):
        self.additional_response()
        resource = required_artifact("resources", None, url=self.url + "later.txt")
        output = BytesIO()
        Image.new("RGB", (1440, 1000), "white").save(output, format="JPEG")
        screenshot = output.getvalue()
        row = save_artifact_record(
            "views",
            build_id=self.build.id,
            source_sha256=self.digest,
            page_index=0,
            width=1440,
            proof={},
            screenshot=screenshot,
            screenshot_sha256=hashlib.sha256(screenshot).hexdigest(),
        )
        persist_artifact_record(row)
        document = {"title": "Original", "language": "de", **dict.fromkeys(["texts", "links", "media", "controls", "frames"], [])}
        for digest, response_hash, assigned in [
            ("c" * 64, resource.sha256, False),
            (self.digest, "0" * 64, False),
            (self.digest, resource.sha256, True),
        ]:
            row.source_sha256 = digest
            persist_artifact_record(row)
            row.proof = {"view": {"requests": [{"url": resource.url, "status": "ARCHIVED", "sha256": response_hash}]}}
            persist_artifact_record(row)
            database.session.commit()
            catalogue = self.catalogue()
            catalogue.rendered_view(0, 1440, document)
            catalogue_archived_responses(catalogue, self.review, self.build.id, self.digest)
            proof = next(item["source"] for item in catalogue.items.values() if item["kind"] == "ARCHIVE_INTEGRITY")
            self.assertEqual(len(proof["unassigned_response_positions"]), 0 if assigned else 1)
