from copy import deepcopy
from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild
from app.phase_state_values import PhaseStateValues
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class IncrementalBuildStateCases(IntegrationCase):
    def test_progress_preserves_complete_restart_state_without_repacking_unchanged_capture(self):
        with self.application.app_context():
            approved_customer(1)
            build = database.session.query(WebsiteBuild).one()
            build.status, build.review, build.commit_sha = "PENDING", None, None
            database.session.commit()
            progress = BuildProgress({"build_id": build.id})
            progress.save("PENDING", independent_website=True, pipeline=initial_pipeline(6))
            pipeline_phase(progress, 6)
            payload = "own-complete-capture-" * 10000
            captured = {"source_url": "https://own.example.invalid/", "pages": [{"text": [payload]}]}
            progress.save("WEBSITE_MAPPING", source=captured, phase_results={"1": {"0": {"data": {"state": {"source": captured}}}}})
            original = deepcopy(progress.state)
            pack = PhaseStateValues.pack

            def guarded_pack(codec, value):
                self.assertIsNot(value, payload, "Unchanged original was packed again")
                return pack(codec, value)

            with patch.object(PhaseStateValues, "pack", guarded_pack):
                for number in range(3):
                    progress.save("WEBSITE_MAPPING", own_progress={"completed": number})
            restarted = BuildProgress({"build_id": build.id})
            self.assertEqual(restarted.state, progress.state)
            self.assertEqual(restarted.state["source"], original["source"])
            self.assertEqual(restarted.state["phase_results"], original["phase_results"])
            progress.state["own_progress"] = {"completed": 42}
            progress.save("WEBSITE_MAPPING")
            self.assertEqual(BuildProgress({"build_id": build.id}).state["own_progress"], {"completed": 42})
            changed = deepcopy(captured)
            changed["pages"][0]["text"].append("Own explicit content correction")
            progress.save("WEBSITE_MAPPING", source=changed)
            self.assertEqual(BuildProgress({"build_id": build.id}).state["source"], changed)
            progress.state.pop("own_progress")
            progress.save("WEBSITE_MAPPING")
            self.assertNotIn("own_progress", BuildProgress({"build_id": build.id}).state)
