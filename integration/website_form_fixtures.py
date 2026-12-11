from contextlib import ExitStack
from copy import deepcopy
from unittest.mock import patch

from app.database import database
from app.demo_access import preview_session
from app.models import User, WebsiteBuild, WebsiteFormBackend
from app.test_cases.source_fixtures import source_page
from app.website_form_transfer import form_key, source_fingerprint
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class WebsiteFormCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.application.config["WEBSITE_LOCAL_PREVIEW"] = False
        self.customer = approved_customer(980)
        self.build = database.session.query(WebsiteBuild).one()
        page = source_page(
            '<form action="/nextshopcms/show.asp?fkt=submit" method="post"><input name="email">'
            '<textarea name="nachricht">Original product context</textarea><input name="f_sicherheitscode">'
            '<img src="/nextshopcms/cmsimagetext-zufall.asp" alt=""><button>Send</button></form>'
        )
        self.original = {"pages": [page]}
        self.key = form_key(page["forms"][0])
        self.backend = WebsiteFormBackend(
            build_id=self.build.id,
            source_sha256=source_fingerprint(self.original),
            contracts={self.key: {"form": deepcopy(page["forms"][0]), "language": "en"}},
            enabled=True,
            preview_recipient="own-preview@example.invalid",
        )
        actor = User(username="own-form-reviewer", role="ADMIN", password_hash="unused")
        database.session.add_all([self.backend, actor])
        database.session.commit()
        self.host = "vorschau." + self.customer.slug + ".bievjucs-websites.de"
        self.base = "https://" + self.host
        self.path = f"/__forms/{self.build.id}/{self.key}"
        self.publication = {"commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
        self.boundary = ExitStack()
        self.addCleanup(self.boundary.close)
        self.boundary.enter_context(patch("app.website_form_access.published_website", return_value=self.publication))
        self.boundary.enter_context(patch("app.website_form_challenge.secrets.choice", return_value="A"))
        self.clock = self.boundary.enter_context(patch("app.website_form_challenge.time.time", return_value=1800000000.0))
        self.client.set_cookie("website_preview", preview_session(self.customer, actor.id), domain=self.host, secure=True)
        original_wsgi = self.application.wsgi_app

        def proxy(environ, start_response):
            path = environ.get("PATH_INFO", "")
            if path.startswith("/__forms/"):
                environ["PATH_INFO"] = "/api/website/forms/" + path[len("/__forms/") :]
            return original_wsgi(environ, start_response)

        self.application.wsgi_app = proxy

    def challenge(self):
        response = self.client.get(self.path + "/challenge.png", base_url=self.base)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.clock.return_value += 3
        return response

    def submit(self, **changes):
        values = {"email": "own-visitor@example.invalid", "nachricht": "Own message äöü <safe>", "f_sicherheitscode": "AAAAAA"}
        values.update(changes)
        return self.client.post(self.path, data=values, base_url=self.base, headers={"Origin": self.base})
