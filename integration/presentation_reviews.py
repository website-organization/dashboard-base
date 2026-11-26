import hashlib
from copy import deepcopy
from datetime import UTC, datetime
from io import BytesIO
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from PIL import Image
from sqlalchemy import inspect

from app.database import database
from app.models import WebsiteImageQuality, WebsitePresentationView
from app.presentation_assessment import presentation_policy
from app.presentation_attestation import validate_presentation_records
from app.presentation_proof import presentation_view
from app.presentation_received import attest_presentation_results, presentation_identifier
from app.website_validation import SiteValidationError
from integration.presentation_fixture import presentation_assessment, presentation_fixture
from integration.support import IntegrationCase
from migrations.versions import presentation_views_47


class PresentationReviewCases(IntegrationCase):
    def setUp(self):
        presentation_fixture(self)

    def test_actual_original_and_target_bytes_are_persisted_with_independent_review_and_exact_input_cache(self):
        with patch("app.presentation_assessment.assess_source_functions", return_value=presentation_assessment()) as model:
            received = deepcopy(self.proof)
            attest_presentation_results(received, self.current, self.build, self.page, self.checked)
            self.assertEqual(model.call_count, 2)
            self.assertEqual([len(call.args[2]) for call in model.call_args_list], [3, 3])
            for call in model.call_args_list:
                context = call.args[0]["original_and_target"]
                self.assertIsNone(context["website_rebuild_plan"]["page_index"])
                self.assertEqual(context["rebuild_plan"]["page_index"], self.page["source_page"])
                self.assertEqual(context["website_rebuild_record_sha256"], self.build.review["rebuild_plan"]["pages"]["global"]["record_sha256"])
            self.assertEqual(database.session.query(WebsitePresentationView).count(), 4)
            self.assertEqual(len(self.build.review["presentation_review"]["pages"]), 2)
            for view in received["views"]:
                presentation_view(view["presentation"], ["index.html"], attested=True)
            validate_presentation_records(self.build.id, self.build.review, self.page, received["views"])
            again = deepcopy(self.proof)
            attest_presentation_results(again, self.current, self.build, self.page, self.checked)
            self.assertEqual(received, again)
            self.assertEqual(model.call_count, 2)
        changed = deepcopy(self.build.review)
        changed["rebuild_plan"]["pages"]["global"]["record_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "anderen Seite, Veröffentlichung"):
            validate_presentation_records(self.build.id, changed, self.page, received["views"])
        changed = deepcopy(self.build.review)
        changed["function_execution"]["identity"]["sequence"] += 1
        with self.assertRaisesRegex(ValueError, "anderen Seite, Veröffentlichung"):
            validate_presentation_records(self.build.id, changed, self.page, received["views"])
        changed = deepcopy(received)
        changed["views"][0]["presentation"][0]["tiles"][0]["image"]["sha256"] = "d" * 64
        with self.assertRaises(ValueError):
            validate_presentation_records(self.build.id, self.build.review, self.page, changed["views"])
        row = database.session.query(WebsitePresentationView).first()
        row.proof = {**row.proof, "path": "foreign.html"}
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "bildbeleg fehlt"):
            validate_presentation_records(self.build.id, self.build.review, self.page, received["views"])

    def test_missing_gapped_foreign_or_changed_capture_cannot_reach_the_model(self):
        for mutation in ["missing", "gap", "foreign", "reused", "claimed_review", "changed_bytes"]:
            candidate = deepcopy(self.proof)
            target = candidate["views"][0]["presentation"][0]
            if mutation == "missing":
                target["tiles"].pop()
            elif mutation == "gap":
                target["height"], target["tiles"][1]["top"] = 2400, 1400
            elif mutation == "foreign":
                target["path"] = "foreign.html"
            elif mutation == "reused":
                target["tiles"][1]["image"] = target["tiles"][0]["image"]
            elif mutation == "claimed_review":
                target["review"] = {"assessment": presentation_assessment()}
            else:
                target["tiles"][0]["image"]["sha256"] = "d" * 64
            with patch("app.presentation_assessment.assess_source_functions") as model, self.subTest(mutation=mutation):
                with self.assertRaises(ValueError):
                    attest_presentation_results(candidate, self.current, self.build, self.page, self.checked)
                model.assert_not_called()

    def test_failed_visual_judgment_keeps_actual_images_and_negative_assessment_without_releasing_preview(self):
        negative = {**presentation_assessment(), "media_usable": False, "findings": ["index.html: Vergrößertes Bild ist unlesbar"]}
        with patch("app.presentation_assessment.assess_source_functions", return_value=negative), self.assertRaises(SiteValidationError) as error:
            attest_presentation_results(deepcopy(self.proof), self.current, self.build, self.page, self.checked)
        self.assertEqual(database.session.query(WebsitePresentationView).count(), 4)
        rows = database.session.query(WebsiteImageQuality).filter_by(policy=presentation_policy).all()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(not row.assessment["review"]["assessment"]["media_usable"] for row in rows))
        self.assertEqual(error.exception.feedback["issues"][0]["code"], "media-quality-failed")
        self.assertEqual([issue["width"] for issue in error.exception.feedback["issues"]], [1440, 390])
        self.assertEqual(self.build.review["presentation_review"]["current"]["status"], "FAILED")

    def test_long_page_keeps_every_persistent_capture_and_partition_review_on_exact_sql_replay(self):
        for view in self.proof["views"]:
            width, target = view["width"], view["presentation"][0]
            for index in range(2, 8):
                image = BytesIO()
                Image.new("RGB", (width, 1000), (index * 20, 50, 100)).save(image, format="JPEG")
                content = image.getvalue()
                name = f"{presentation_identifier(self.current['id'])}-{width}-{index:03}.jpg"
                path = self.responses / name
                path.write_bytes(content)
                path.chmod(0o640)
                target["tiles"].append(
                    {"top": index * 800, "image": {"file": name, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}}
                )
            target["height"] = 6600
        self.checked = datetime.now(UTC)
        with patch("app.presentation_assessment.assess_source_functions", return_value=presentation_assessment()) as model:
            received = deepcopy(self.proof)
            attest_presentation_results(received, self.current, self.build, self.page, self.checked)
            self.assertEqual(model.call_count, 4)
            self.assertEqual([len(call.args[2]) for call in model.call_args_list], [8, 3, 8, 3])
            self.assertEqual(database.session.query(WebsitePresentationView).count(), 16)
            validate_presentation_records(self.build.id, self.build.review, self.page, received["views"])
            again = deepcopy(self.proof)
            attest_presentation_results(again, self.current, self.build, self.page, self.checked)
            self.assertEqual(again, received)
            self.assertEqual(model.call_count, 4)
        changed = deepcopy(received)
        changed["views"][0]["presentation"][0]["review"]["partitions"].pop()
        with self.assertRaises(ValueError):
            validate_presentation_records(self.build.id, self.build.review, self.page, changed["views"])

    def test_presentation_migration_preserves_build_and_roundtrips_its_actual_model_schema(self):
        with database.engine.begin() as connection:
            WebsitePresentationView.__table__.drop(connection)
            with Operations.context(MigrationContext.configure(connection)):
                presentation_views_47.upgrade()
            inspector = inspect(connection)
            self.assertEqual(
                {column["name"] for column in inspector.get_columns("website_presentation_views")},
                set(WebsitePresentationView.__table__.columns.keys()),
            )
            self.assertEqual(inspector.get_foreign_keys("website_presentation_views")[0]["options"]["ondelete"], "CASCADE")
            with Operations.context(MigrationContext.configure(connection)):
                presentation_views_47.downgrade()
            self.assertNotIn("website_presentation_views", inspect(connection).get_table_names())
            WebsitePresentationView.__table__.create(connection)
