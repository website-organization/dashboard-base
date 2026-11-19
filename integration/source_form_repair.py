from copy import deepcopy

from app.build_progress import BuildProgress
from app.database import database
from app.models import Job, JobLog, WebsiteBuild
from app.website_validation import SiteValidationError
from integration.source_form_fixtures import SourceFormCase


class SourceFormRepairCases(SourceFormCase):
    def test_real_formatter_and_postgresql_repair_preserve_original_contracts_before_preparation_without_publication(self):
        original = deepcopy(self.original)
        self.generate(repair=True)
        self.assertEqual(len(self.briefs), 2)
        self.assertNotIn("validation_feedback", self.briefs[0])
        self.assert_feedback(self.briefs[1]["validation_feedback"])
        repair_source = deepcopy(self.briefs[1]["original_website"])
        for index, page in enumerate(repair_source["pages"]):
            self.assertEqual(page.pop("source_page_index"), index)
            references = page.pop("text_refs")
            sections = page.pop("text_sections")
            self.assertEqual([(entry["start"], entry["end"]) for entry in sections], [(0, len(page["text"]))])
            self.assertTrue(all(type(entry["expanded_lines"]) is int and entry["expanded_lines"] > 0 for entry in sections))
            self.assertEqual([entry["ref"] for entry in references], [f"{{{{text:{index}:{position}}}}}" for position in range(len(page["text"]))])
            self.assertTrue(all(type(entry["lines"]) is int and entry["lines"] > 0 for entry in references))
        self.assertEqual(repair_source, original)
        restarted = BuildProgress(self.payload)
        self.assertEqual((restarted.state["stage"], restarted.state["repair_round"]), ("PREPARED", 1))
        self.assertIsNone(restarted.state["validation_error"])
        self.assertEqual(restarted.state["checks"]["original_forms"], "PASSED")
        self.assertEqual(restarted.state["checks"]["form_submission"], "PENDING")
        self.assertEqual(restarted.state["formatting"]["tool"], "root-prettier")
        self.assertEqual(sorted(restarted.state["formatting"]["files"]), ["index.html", "pages/page-2.html", "pages/page-3.html"])
        self.assertEqual(self.original, original)
        build = database.session.get(WebsiteBuild, self.payload["build_id"])
        self.assertEqual((build.status, build.commit_sha), ("PREPARED", None))
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)
        events = [entry.event for entry in database.session.query(JobLog).order_by(JobLog.id)]
        self.assertEqual(events.count("BUILD:REPAIR_PENDING"), 1)
        self.assertEqual(events.count("BUILD:REPAIRING"), 1)
        self.assertEqual(events[-1], "BUILD:PREPARED")

    def test_exhausted_two_repairs_persist_precise_failure_without_publishing_or_claiming_form_submission(self):
        with self.assertRaises(SiteValidationError) as failure:
            self.generate(repair=False)
        self.assertEqual(len(self.briefs), 3)
        for brief in self.briefs[1:]:
            self.assert_feedback(brief["validation_feedback"])
        self.assert_feedback(failure.exception.feedback)
        restarted = BuildProgress(self.payload)
        self.assertEqual((restarted.state["stage"], restarted.state["repair_round"]), ("VALIDATION_FAILED", 2))
        self.assertEqual(restarted.state["validation_error"], failure.exception.feedback)
        self.assertNotIn("checks", restarted.state)
        build = database.session.get(WebsiteBuild, self.payload["build_id"])
        self.assertEqual((build.status, build.commit_sha), ("VALIDATION_FAILED", None))
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), self.source.before)
        self.assertEqual(database.session.query(Job).filter_by(kind="PREVIEW").count(), 0)
        events = [entry.event for entry in database.session.query(JobLog).order_by(JobLog.id)]
        self.assertEqual(events.count("BUILD:REPAIR_PENDING"), 2)
        self.assertEqual(events.count("BUILD:REPAIRING"), 2)
        self.assertEqual(events[-1], "BUILD:VALIDATION_FAILED")
