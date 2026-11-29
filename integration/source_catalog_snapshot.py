import hashlib
from copy import deepcopy
from unittest.mock import patch

from app.build_artifact_records import artifact_records
from app.database import database
from app.models import WebsiteBuild
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_catalog_capture import parsed_catalog_response
from app.source_catalog_contract import catalog_controls
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class OriginalCatalogSnapshotCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.url = "https://own-source.example.invalid/"
        self.endpoint = self.url + "anwendungen-produkte.asp"
        self.html = b"<p>Original</p><a href=\"javascript:anw(31,'de')\">Auftauen</a>"
        self.response = b'<h3><a href="product">Originalprodukt</a></h3><p>Originalbeschreibung</p>'
        page = source_page(self.html.decode(), self.url)
        page.update(aliases=[], document_sha256=hashlib.sha256(self.html).hexdigest())
        state = {**catalog_controls(page)[0], **parsed_catalog_response(self.endpoint, "text/html", self.response)}
        page["catalog_states"] = [state]
        self.source = {"source_url": self.url, "pages": [page]}
        self.archive = self.directory / "catalog-archive"
        self.archive.mkdir(mode=0o700)

    def capture(self, include_response=True):
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(self.archive)
            capture_source_response(self.url, self.url, "text/html", self.html)
            if include_response:
                capture_source_response(self.endpoint, self.endpoint, "text/html", self.response)

    def test_catalog_snapshot_requires_the_real_response_and_rejects_changed_product_assignments(self):
        self.capture(include_response=False)
        with self.assertRaisesRegex(ValueError, "Originalzustände fehlen"):
            store_source_snapshot(self.build.id, self.source, self.archive)
        self.capture()
        for change in ["text", "links", "url"]:
            source = deepcopy(self.source)
            state = source["pages"][0]["catalog_states"][0]
            if change == "text":
                state["text"] = ["Erfundene Produktbeschreibung"]
            elif change == "links":
                state["links"][0]["url"] = self.url + "different-product"
            else:
                state["url"] = self.url + "other/anwendungen-produkte.asp"
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Antwortbytes|Antwortherkunft"):
                store_source_snapshot(self.build.id, source, self.archive)
            database.session.rollback()
            self.assertEqual(len(artifact_records("resources", None)), 0)
        result = store_source_snapshot(self.build.id, self.source, self.archive)
        self.assertEqual((result["resources"], result["status"]), (2, "CAPTURED_NOT_AUDITED"))
        database.session.expire_all()
        bodies = {row.content for row in artifact_records("resources", None)}
        self.assertEqual(bodies, {self.html, self.response})
