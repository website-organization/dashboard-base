from unittest.mock import patch

from sqlalchemy import select

from app.database import database
from app.interactive_definition import interactive_control
from app.interactive_portal import inspect_interactive_live, request_interactive_update
from app.models import MockBrowserTask, UpdateRequest
from app.portal_updates import submit_portal_update
from integration.interactive_completion_fixtures import InteractiveCompletionCase


class InteractiveUpdateBoundaryCases(InteractiveCompletionCase):
    def next_prompt(self):
        return submit_portal_update(self.customer, "Bitte ergänzen Sie einen weiteren sichtbaren Absatz.", "b" * 32, [])

    def test_manual_prompt_submitted_after_first_live_publication_before_observation_is_not_swallowed(self):
        self.ready_for_cleanup(updates=0)
        prompt = self.next_prompt()
        self.case.stage = self.run.stage = "LIVE"
        database.session.commit()
        with patch("app.interactive_state.interactive_view_evidence", return_value=None):
            inspect_interactive_live(self.case)
            request_interactive_update(self.case)
        self.assertEqual((self.case.stage, self.case.report.get("update_request_id")), ("UPDATED_BUILD", prompt.update_request_id))
        self.assertEqual(interactive_control(self.run.report)["updates"], 0)
        self.assertEqual(database.session.query(UpdateRequest).count(), 1)
        self.assertEqual(list(database.session.scalars(select(MockBrowserTask.operation))), ["live"])

    def test_next_manual_prompt_after_published_update_is_preserved_and_only_completed_version_is_counted(self):
        current = submit_portal_update(self.customer, "Bitte ändern Sie den sichtbaren Willkommenstext.", "a" * 32, [])
        update = database.session.get(UpdateRequest, current.update_request_id)
        update.status = "PUSHED"
        self.build.update_request_id = update.id
        database.session.commit()
        self.ready_for_cleanup(updates=0)
        prompt = self.next_prompt()
        self.case.stage = self.run.stage = "UPDATED_LIVE"
        database.session.commit()
        with patch("app.interactive_state.interactive_view_evidence", return_value=None):
            inspect_interactive_live(self.case, updated=True)
            request_interactive_update(self.case)
        self.assertEqual(self.case.report["update_baseline_id"], update.id)
        self.assertEqual((self.case.stage, self.case.report["update_request_id"]), ("UPDATED_BUILD", prompt.update_request_id))
        self.assertEqual(interactive_control(self.run.report)["updates"], 1)
        self.assertEqual(self.case.report["completed_update_builds"], [self.build.id])
        self.assertEqual(database.session.query(UpdateRequest).count(), 2)
