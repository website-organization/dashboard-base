import hashlib
import json
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect

from app.build_progress import BuildProgress
from app.build_steps import events
from app.database import database
from app.models import Target, WebsiteBuild, WebsiteSourceResource
from app.source_capture_archive import capture_source_response, configure_source_capture, private_capture_directory
from app.source_capture_build import prepare_source_capture
from app.source_snapshot import store_source_snapshot
from app.test_cases.source_fixtures import source_page
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class ActualSourceSnapshotCases(IntegrationCase):
    def test_every_recorded_step_can_be_saved_in_the_actual_build_status_column(self):
        self.build.status, self.build.review = "PENDING", None
        database.session.commit()
        progress = BuildProgress({"build_id": self.build.id})
        for stage in events:
            with self.subTest(stage=stage):
                progress.save(stage)
                self.assertEqual(database.session.get(WebsiteBuild, self.build.id).status, stage)

    def test_initial_capture_saves_original_bytes_before_the_first_generation_step(self):
        database.session.get(Target, self.customer.target_id).url = self.url
        self.build.status, self.build.review = "PENDING", None
        database.session.commit()
        progress = BuildProgress({"build_id": self.build.id})
        workspace = SimpleNamespace(fingerprint=lambda: "f" * 64, inventory=lambda: {})
        repository = SimpleNamespace(git=lambda *arguments: "a" * 40)

        def collect(address, archive_directory):
            self.assertEqual(address, self.url)
            with patch("app.source_capture_archive.capture", None):
                configure_source_capture(archive_directory)
                capture_source_response(self.url, self.url, "text/html", self.html)
            return self.source

        prepare_source_capture(progress, workspace, repository, self.directory, collect)
        self.assertEqual(progress.state["original_snapshot"]["status"], "CAPTURED_NOT_AUDITED")
        self.assertEqual(progress.state["generation_next_page"], 0)
        self.assertEqual(progress.state["text_section_policy"], 3)
        self.assertNotIn("response", progress.state)
        self.assertEqual(database.session.query(WebsiteSourceResource).one().content, self.html)
        self.assertEqual(progress.state["build_steps"]["original_pages"]["status"], "PASSED")
        self.assertEqual(progress.state["build_steps"]["original_functions"]["status"], "PASSED")
        self.assertEqual(progress.state["build_steps"].get("original_verification", {}).get("status", "PENDING"), "PENDING")

    def test_source_resource_migration_round_trip_retains_constraints_in_actual_postgresql(self):
        database.session.commit()
        migration = import_module("migrations.versions.source_resources_43")
        with database.engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL lock_timeout='5s'")
            WebsiteSourceResource.__table__.drop(connection)
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
                first = inspect(connection)
                self.assertEqual(first.get_unique_constraints("website_source_resources")[0]["name"], "uq_source_resource_snapshot_key")
                self.assertEqual(first.get_foreign_keys("website_source_resources")[0]["options"]["ondelete"], "CASCADE")
                migration.downgrade()
                self.assertFalse(inspect(connection).has_table("website_source_resources"))
                migration.upgrade()
                self.assertTrue(inspect(connection).has_table("website_source_resources"))

    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.customer = approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.archive = self.directory / "original-source"
        self.archive.mkdir(mode=0o700)
        self.url = "https://own-source.example.invalid/"
        self.html = b"<title>Original</title><p>Original information</p>"
        page = {**source_page(self.html.decode(), self.url), "aliases": [self.url], "document_sha256": hashlib.sha256(self.html).hexdigest()}
        self.source = {"source_url": self.url, "pages": [page]}

    def capture(self):
        with patch("app.source_capture_archive.capture", None):
            configure_source_capture(self.archive)
            capture_source_response(self.url, self.url, "Text/HTML; charset=UTF-8", self.html)
            capture_source_response(self.url + "style.css", self.url + "style.css", "text/css", b"body{color:black}")
            capture_source_response(self.url + "empty.txt", self.url + "empty.txt", "text/plain", b"")
            capture_source_response(self.url, self.url, "Text/HTML; charset=UTF-8", self.html)

    def test_original_bodies_persist_exactly_once_and_remain_distinct_from_generated_assets(self):
        self.capture()
        result = store_source_snapshot(self.build.id, self.source, self.archive)
        self.assertEqual((result["resources"], result["status"]), (3, "CAPTURED_NOT_AUDITED"))
        self.assertEqual(store_source_snapshot(self.build.id, self.source, self.archive), result)
        rows = database.session.query(WebsiteSourceResource).filter_by(build_id=self.build.id).all()
        self.assertEqual(len(rows), 3)
        self.assertEqual({row.content for row in rows}, {self.html, b"body{color:black}", b""})
        self.assertTrue(all(hashlib.sha256(row.content).hexdigest() == row.sha256 for row in rows))
        database.session.expire_all()
        self.assertEqual(database.session.query(WebsiteSourceResource).count(), 3)

    def test_changed_original_body_or_missing_document_never_becomes_a_saved_snapshot(self):
        self.capture()
        path = self.archive / (hashlib.sha256(self.html).hexdigest() + ".body")
        path.write_bytes(b"Changed original")
        with self.assertRaisesRegex(ValueError, "Herkunftsnachweis"):
            store_source_snapshot(self.build.id, self.source, self.archive)
        database.session.rollback()
        self.assertEqual(database.session.query(WebsiteSourceResource).count(), 0)
        path.write_bytes(self.html)
        index = self.archive / "index.json"
        manifest = json.loads(index.read_text())
        manifest["resources"] = [entry for entry in manifest["resources"] if entry["sha256"] != hashlib.sha256(self.html).hexdigest()]
        index.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "Originaldokument"):
            store_source_snapshot(self.build.id, self.source, self.archive)
        database.session.rollback()
        self.assertEqual(database.session.query(WebsiteSourceResource).count(), 0)

    def test_source_archive_rejects_public_directories_and_symbolic_body_links(self):
        self.capture()
        self.archive.chmod(0o750)
        with self.assertRaisesRegex(ValueError, "geschütztes"):
            private_capture_directory(self.archive)
        self.archive.chmod(0o700)
        path = self.archive / (hashlib.sha256(self.html).hexdigest() + ".body")
        other = self.directory / "other-body"
        other.write_bytes(self.html)
        path.unlink()
        path.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "geschützte"):
            store_source_snapshot(self.build.id, self.source, self.archive)
        self.assertEqual(database.session.query(WebsiteSourceResource).count(), 0)
