import shlex
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.models import Job, UpdateRequest, WebsiteBuild
from app.update_generation import generate_update
from app.website_updates import unchanged_update
from app.website_validation import SiteValidationError
from integration.update_recovery_fixtures import UpdateRecoveryCase


class ActualUpdateGenerationCases(UpdateRecoveryCase):
    def setUp(self):
        super().setUp()
        self.document = (
            '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
            '<body><h1>Eigene bestehende Website</h1><form action="/own-send" method="post">'
            '<label>Nachricht<input name="message" required></label><button type="submit">Senden</button></form></body></html>'
        )
        (self.seed / "all_websites" / self.customer.slug / "index.html").write_text(self.document.replace("><", ">\n<"))
        recipe = self.seed / "justfile"
        prettier = shlex.quote(str(Path("node_modules/.bin/prettier").resolve()))
        recipe.write_text("set positional-arguments\n\n" + recipe.read_text() + f'\nformat-source *files:\n    {prettier} --write "$@"\n')
        self.commit_seed("Own existing update source and real formatter")
        self.remote_before = self.source.git(self.source.remote, "rev-parse", "main")
        self.briefs = []

    def generate(self, repair):
        def agent(workspace, brief, **options):
            self.briefs.append(deepcopy(brief))
            content = self.document.replace("Eigene bestehende Website", "Eigene aktualisierte Website")
            if not repair or len(self.briefs) == 1:
                content = content.replace('action="/own-send"', 'action="/wrong-send"')
            return {"files": [{"path": "index.html", "content": content.replace("><", ">\n<")}], "delete": []}

        with self.repository(changed=False) as repository, patch("app.agent_generation.generate_changes", side_effect=agent):
            return generate_update(self.progress, repository, self.directory)

    def test_unchanged_authorized_update_finishes_without_commit_or_preview_and_preserves_foreign_assets(self):
        with (
            self.repository(changed=False) as repository,
            patch("app.agent_generation.generate_changes", return_value={"files": [], "delete": []}) as agent,
        ):
            self.assertFalse(generate_update(self.progress, repository, self.directory))
            agent.assert_called_once()
            unchanged_update(self.progress)
        build = database.session.get(WebsiteBuild, self.progress.build_id)
        request = database.session.get(UpdateRequest, build.update_request_id)
        self.assertEqual((build.status, request.status, build.commit_sha), ("UNCHANGED", "UNCHANGED", None))
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.remote_before)
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)
        self.assertEqual(self.assets[1].content, b"Own cached bytes")

    def test_real_update_repair_retains_existing_form_and_records_exact_prepared_checks_without_publication(self):
        self.assertTrue(self.generate(repair=True))
        self.assertEqual(len(self.briefs), 2)
        self.assertNotIn("validation_feedback", self.briefs[0])
        self.assertTrue(self.briefs[1]["validation_feedback"]["issues"])
        state = BuildProgress(self.payload).state
        self.assertEqual((state["stage"], state["repair_round"]), ("PREPARED", 1))
        self.assertEqual(state["checks"]["existing_forms"], "PASSED")
        self.assertEqual(state["checks"]["update_scope"], "PASSED")
        self.assertEqual(state["formatting"]["tool"], "root-prettier")
        self.assertIsNone(state["validation_error"])
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.remote_before)
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)

    def test_two_failed_update_repairs_preserve_precise_failure_and_never_push_or_enqueue_preview(self):
        with self.assertRaises(SiteValidationError) as failure:
            self.generate(repair=False)
        self.assertEqual(len(self.briefs), 3)
        state = BuildProgress(self.payload).state
        self.assertEqual((state["stage"], state["repair_round"]), ("VALIDATION_FAILED", 2))
        self.assertEqual(state["validation_error"], failure.exception.feedback)
        self.assertTrue(state["validation_error"]["issues"])
        self.assertNotIn("checks", state)
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.remote_before)
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)
        self.assertEqual(self.assets[1].content, b"Own cached bytes")
