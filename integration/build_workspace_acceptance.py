from types import SimpleNamespace

from app.acceptance_contract import checks
from app.acceptance_preview import finish_acceptance
from app.acceptance_report import digest
from app.build_artifact_files import artifact_directory
from app.build_website_artifacts import store_website_artifact
from app.database import database
from app.models import WebsiteBuild
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class WorkspaceAcceptanceCases(IntegrationCase):
    def test_successful_shared_acceptance_copies_the_exact_candidate_to_final_preview(self):
        with self.application.app_context():
            approved_customer(1)
            build = database.session.query(WebsiteBuild).one()
            site = self.directory / "candidate"
            site.mkdir()
            (site / "index.html").write_text("Own accepted website")
            (site / "photo.webp").write_bytes(b"Own accepted binary media")
            publication = {"source_tree": "a" * 40, "commit": "b" * 40, "sequence": 1}
            files = {"index.html": "c" * 64}
            identity = {
                **{key: digest(None) for key in ("rebuild", "update", "contracts", "functions")},
                "original": digest({}),
                "source_tree": publication["source_tree"],
                "artifact": publication,
                "artifact_files": digest(files),
            }
            review = {
                "pipeline": {"round": 1, "phase": 4, "rounds": []},
                "validated_release": publication,
                "validated_artifact": {"files": files},
                "acceptance": {
                    "policy": 1,
                    "plan": {"complete": True, "identity": identity, "checks": [{"id": name, "required": True} for name in checks]},
                    "checks": {name: {"status": "PASSED", "evidence": publication} for name in checks},
                },
            }
            build.review = review
            store_website_artifact(SimpleNamespace(build_id=build.id, state=review), SimpleNamespace(site=site), publication["source_tree"])
            self.assertTrue(finish_acceptance(build, publication))
            final = artifact_directory(build.id).parent / "finale_vorschau"
            self.assertEqual((final / "index.html").read_text(), "Own accepted website")
            self.assertEqual((final / "photo.webp").read_bytes(), b"Own accepted binary media")
            self.assertEqual(build.review["pipeline"]["status"], "PASSED")
