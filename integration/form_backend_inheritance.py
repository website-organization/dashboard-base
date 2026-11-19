from copy import deepcopy

from app.build_progress import BuildProgress
from app.database import database
from app.models import AuditLog, WebsiteBuild, WebsiteFormBackend
from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.test_cases.source_fixtures import source_page
from app.website_form_inheritance import inherit_form_backend
from app.website_form_transfer import form_key, source_fingerprint, transferred_source
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class ActualFormInheritanceCases(IntegrationCase):
    def test_inherited_form_backend_refreshes_known_original_language_without_changing_the_previous_approval(self):
        self.prepare()
        original = deepcopy(self.approved.contracts)
        self.source["pages"][0]["language"] = "de"
        self.progress.save("SOURCE_READY", source=deepcopy(self.source))
        inherit_form_backend(self.progress)
        inherited = database.session.get(WebsiteFormBackend, self.current.id)
        self.assertEqual(inherited.contracts[form_key(self.form)]["language"], "de")
        self.assertEqual(self.approved.contracts, original)

    def prepare(self):
        self.customer = approved_customer(1)
        url = "https://own-source.example.invalid/"
        markup = '<form action="/nextshopcms/show.asp?fkt=submit" method="post"><input name="email" type="email" required></form>'
        markup += '<img src="/nextshopcms/cmsimagetext-zufall.asp" alt="CAPTCHA">'
        self.source = {"source_url": url, "pages": [source_page(markup, url)]}
        self.form = self.source["pages"][0]["forms"][0]
        self.previous = database.session.query(WebsiteBuild).one()
        self.previous.review = {"source": deepcopy(self.source), "form_backend_id": self.previous.id}
        self.approved = WebsiteFormBackend(
            build_id=self.previous.id,
            source_sha256=source_fingerprint(self.source),
            contracts={form_key(self.form): {"form": deepcopy(self.form)}},
            preview_recipient="own-preview@example.invalid",
            enabled=True,
            version=1,
        )
        database.session.add(self.approved)
        self.current = WebsiteBuild(customer_id=self.customer.id, status="PENDING")
        database.session.add(self.current)
        database.session.commit()
        self.progress = BuildProgress({"build_id": self.current.id})
        self.progress.save("SOURCE_READY", source=deepcopy(self.source))

    def test_identical_approved_customer_forms_are_rebound_without_mutating_the_prior_approval(self):
        self.prepare()
        original = deepcopy(self.previous.review)
        inherit_form_backend(self.progress)
        backend = database.session.get(WebsiteFormBackend, self.current.id)
        self.assertEqual(backend.preview_recipient, self.approved.preview_recipient)
        self.assertEqual(backend.contracts, self.approved.contracts)
        self.assertEqual(backend.source_sha256, source_fingerprint(self.source))
        self.assertEqual(self.progress.state["form_backend_id"], self.current.id)
        self.assertEqual(self.progress.state["form_backend_source_build"], self.previous.id)
        check_source_functions(transferred_source(self.progress))
        self.assertEqual(self.previous.review, original)
        self.assertEqual(database.session.query(AuditLog).filter_by(action="INHERIT_APPROVED_FORM_BACKEND").count(), 1)
        inherit_form_backend(self.progress)
        self.assertEqual(database.session.query(WebsiteFormBackend).count(), 2)

    def test_changed_fields_source_or_customer_never_inherit_an_old_form_permission(self):
        self.prepare()
        changed = deepcopy(self.source)
        changed["pages"][0]["forms"][0]["fields"][0]["required"] = False
        other_source = {**deepcopy(self.source), "source_url": "https://other.example.invalid/"}
        for source in [changed, other_source]:
            self.progress.save("SOURCE_READY", source=source)
            inherit_form_backend(self.progress)
            self.assertNotIn("form_backend_id", self.progress.state)
            self.assertIsNone(database.session.get(WebsiteFormBackend, self.current.id))
            with self.assertRaises(SourceFunctionUnavailable):
                check_source_functions(transferred_source(self.progress))
        self.progress.save("SOURCE_READY", source=deepcopy(self.source))
        foreign = approved_customer(2)
        self.previous.customer_id = foreign.id
        database.session.commit()
        inherit_form_backend(self.progress)
        self.assertNotIn("form_backend_id", self.progress.state)

    def test_latest_disabled_backend_does_not_resurrect_an_older_enabled_approval(self):
        self.prepare()
        disabled = WebsiteBuild(customer_id=self.customer.id, status="PUSHED")
        database.session.add(disabled)
        database.session.flush()
        disabled.review = {"source": deepcopy(self.source), "form_backend_id": disabled.id}
        database.session.add(
            WebsiteFormBackend(
                build_id=disabled.id,
                source_sha256=source_fingerprint(self.source),
                contracts=deepcopy(self.approved.contracts),
                preview_recipient=self.approved.preview_recipient,
                enabled=False,
                version=1,
            )
        )
        database.session.commit()
        inherit_form_backend(self.progress)
        self.assertNotIn("form_backend_id", self.progress.state)
        self.assertIsNone(database.session.get(WebsiteFormBackend, self.current.id))
