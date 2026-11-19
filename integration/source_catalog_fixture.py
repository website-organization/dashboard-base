import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.agent_workspace import AgentWorkspace
from app.build_progress import BuildProgress
from app.database import database
from app.models import Target, WebsiteBuild
from app.source_capture_archive import capture_source_response, configure_source_capture
from app.source_catalog_capture import parsed_catalog_response
from app.source_catalog_contract import catalog_controls
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page, viewport
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class CatalogIntegrationCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        customer = approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.url = "https://own-source.example.invalid/"
        database.session.get(Target, customer.target_id).url = self.url
        self.html = (
            b'<p>OurCompany</p><div class="letter"><h2>A</h2><div class="gruppe"><h3>Auftauen</h3>'
            b"<a href=\"javascript:anw(31,'de')\">Auftauanlagen</a></div></div>"
            b'<a href="contact">Kontakt</a>'
        )
        self.detail = b"<p>Originalprodukt</p>"
        self.contact = b"<p>Kontakt</p>"
        self.fragment = (
            b'<div class="box1"><a href="product"><img src="image.png"></a><h3><a href="product">Originalprodukt</a></h3>'
            b'<a href="product">Beschreibung</a><a href="product">Details</a></div>'
        )
        pages = [
            source_page(self.html.decode(), self.url),
            source_page(self.detail.decode(), self.url + "product"),
            source_page(self.contact.decode(), self.url + "contact"),
        ]
        for page, content in zip(pages, [self.html, self.detail, self.contact], strict=True):
            page.update(aliases=[], document_sha256=hashlib.sha256(content).hexdigest())
        state = {**catalog_controls(pages[0])[0], **parsed_catalog_response(self.url + "anwendungen-produkte.asp", "text/html", self.fragment)}
        pages[0]["catalog_states"] = [state]
        self.source = {"source_url": self.url, "pages": pages}
        archive = self.directory / "archive"
        archive.mkdir(mode=0o700)
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(archive)
            for url, content in [
                (self.url, self.html),
                (self.url + "product", self.detail),
                (self.url + "contact", self.contact),
                (state["url"], self.fragment),
            ]:
                capture_source_response(url, url, "text/html", content)
        snapshot = store_source_snapshot(self.build.id, self.source, archive)
        self.build.review = None
        database.session.commit()
        self.progress = BuildProgress({"build_id": self.build.id})
        self.workspace = AgentWorkspace(self.directory, customer.slug)
        image = BytesIO()
        Image.new("RGB", (4, 4), "navy").save(image, "PNG")
        self.image = image.getvalue()
        self.workspace.receive_media({"assets/own.png": self.image})
        self.library = [
            {
                "url": self.url + "image.png",
                "path": "assets/own.png",
                "quality": "NATIVE_SIZE",
                "width": 4,
                "height": 4,
                "sha256": hashlib.sha256(self.image).hexdigest(),
            }
        ]
        self.progress.save("SOURCE_MEDIA_READY", source=self.source, original_snapshot=snapshot, media_library=self.library)

    def mount(self):
        binding = self.progress.state["catalog_bindings"][0]
        self.workspace.apply(
            {
                "files": [
                    {
                        "path": "index.html",
                        "content": viewport
                        + '\n<p>OurCompany</p>\n<a href="pages/page-3.html">Kontakt</a>\n'
                        + '<div data-source-catalog-root="'
                        + binding["prefix"]
                        + '"></div>\n',
                    },
                    {"path": "pages/page-2.html", "content": viewport + "\n<p>Originalprodukt</p>\n"},
                    {"path": "pages/page-3.html", "content": viewport + "\n<p>Kontakt</p>\n"},
                ],
                "delete": [],
            }
        )
