import base64
import shutil
from unittest.mock import patch

from app.domain_probe import probe_context, probe_serializer
from integration.domain_fixtures import ready_domain
from integration.support import IntegrationCase


def probe_header(token, username="deployment", scheme="Basic"):
    return scheme + " " + base64.b64encode((username + ":" + token).encode()).decode()


class DomainProbeCase(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)
        self.production = self.directory / "own-hosting" / "production-websites"
        self.production.mkdir(parents=True, mode=0o700)
        shutil.copytree(self.selected.preview.root / self.selected.customer.slug, self.production / self.selected.customer.slug, symlinks=True)
        self.application.config["WEBSITE_PRODUCTION_STORAGE_DIRECTORY"] = str(self.production)

    def header(self, context=None, issued=None):
        context = probe_context(self.selected.domain) if context is None else context
        if issued is None:
            return probe_header(probe_serializer().dumps(context))
        with patch("itsdangerous.timed.TimestampSigner.get_timestamp", return_value=issued):
            return probe_header(probe_serializer().dumps(context))

    def authorization(self, **changes):
        headers = {
            "X-Website-Mode": "production",
            "X-Website-Host": self.selected.domain.hostname,
            "X-Website-Slug": self.selected.customer.slug,
            "Authorization": self.header(),
            **changes,
        }
        return self.client.get("/api/website/authorize", headers=headers)
