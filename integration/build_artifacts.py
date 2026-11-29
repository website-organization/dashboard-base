import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text

from app.build_artifact_files import artifact_directory, write_artifact_file
from app.build_artifact_records import artifact_records, required_artifact, save_artifact_record
from app.build_artifact_state import load_build_state, store_build_state
from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild
from integration.fixtures import approved_customer
from integration.support import IntegrationCase

tables = ("website_source_resources", "website_original_views", "website_original_catalogues", "website_rebuild_plans")


class BuildArtifactCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()

    def save_resource(self, number=0):
        content = ("own-original-" + str(number)).encode()
        digest = hashlib.sha256(content).hexdigest()
        return save_artifact_record(
            "resources",
            self.build.id,
            source_sha256="a" * 64,
            resource_key=digest,
            url="https://original.example.invalid/" + str(number),
            final_url="https://original.example.invalid/" + str(number),
            sha256=digest,
            size=len(content),
            content_type="text/html",
            content=content,
        )

    def test_original_bytes_and_references_live_only_in_the_build_directory(self):
        row = self.save_resource()
        fresh = required_artifact("resources", self.build.id, resource_key=row.resource_key)
        self.assertEqual(fresh.content, b"own-original-0")
        directory = artifact_directory(self.build.id)
        manifest = json.loads((directory / "manifest.json").read_text())
        self.assertEqual(manifest["build_id"], self.build.id)
        self.assertEqual(len(manifest["records"]["resources"]), 1)
        self.assertTrue((directory / "schleife_1" / "phase_1" / (row.sha256 + ".body")).is_file())
        self.assertTrue(all(not inspect(database.engine).has_table(name) for name in tables))

    def test_restart_loads_full_state_while_database_contains_only_business_summary(self):
        self.build.status, self.build.review = "PENDING", None
        database.session.commit()
        build_id = self.build.id
        progress = BuildProgress({"build_id": build_id})
        progress.save(
            "SOURCE_FILES_READY",
            source={"source_url": "https://original.example.invalid/", "pages": [{"text": "Own original"}]},
            original_snapshot={"source_sha256": "b" * 64, "manifest_sha256": "c" * 64},
        )
        expected = progress.state
        database.session.remove()
        self.assertEqual(BuildProgress({"build_id": build_id}).state, expected)
        stored = database.session.execute(text("SELECT review FROM website_builds WHERE id=:id"), {"id": build_id}).scalar_one()
        self.assertNotIn("original_snapshot", stored)
        self.assertNotIn("pages", stored["source"])
        self.assertNotIn("sha256", json.dumps(stored))

    def test_interrupted_manifest_commit_keeps_previous_checkpoint_readable(self):
        old = {"stage": "SOURCE_FILES_READY", "original_snapshot": {"source_sha256": "a" * 64}}
        store_build_state(self.build.id, old)

        def interrupted(path, content):
            if path.name == "manifest.json":
                raise OSError("Own interrupted manifest commit")
            write_artifact_file(path, content)

        with patch("app.build_artifact_files.write_artifact_file", side_effect=interrupted), self.assertRaises(OSError):
            store_build_state(self.build.id, {"stage": "REBUILD_PLANNED"})
        self.assertEqual(load_build_state(self.build.id, None), old)

    def test_altered_original_bytes_and_symlinks_are_rejected(self):
        row = self.save_resource()
        path = artifact_directory(self.build.id) / row._files["content"]["file"]
        path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            _ = required_artifact("resources", self.build.id).content
        path.unlink()
        path.symlink_to(self.directory / "outside")
        with self.assertRaises((OSError, ValueError)):
            _ = required_artifact("resources", self.build.id).content

    def test_parallel_writes_preserve_all_manifest_entries(self):
        build_id = self.build.id

        def save(number):
            with self.application.app_context():
                save_artifact_record(
                    "plans", build_id, page_index=number, input_sha256=str(number), record={"page": number}, record_sha256=str(number)
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(save, range(12)))
        self.assertEqual(len(artifact_records("plans", build_id)), 12)

    def test_cleanup_migration_removes_legacy_tables_and_capture_payload_without_losing_customer(self):
        build_id = self.build.id
        database.session.commit()
        with database.engine.begin() as connection, Operations.context(MigrationContext.configure(connection)):
            connection.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
            for name in ("source_resources_43", "original_views_44", "original_catalogues_45", "rebuild_plans_46"):
                import_module("migrations.versions." + name).upgrade()
            legacy = {
                "stage": "PUSHED",
                "source": {"source_url": "https://original.example.invalid/", "pages": ["old"]},
                "original_snapshot": {"manifest_sha256": "d" * 64},
                "checks": {"lint": "PASSED"},
            }
            connection.execute(
                text("UPDATE website_builds SET review=CAST(:review AS jsonb) WHERE id=:id"), {"id": build_id, "review": json.dumps(legacy)}
            )
            import_module("migrations.versions.build_artifacts_49").upgrade()
            self.assertTrue(all(not inspect(connection).has_table(name) for name in tables))
            stored = connection.execute(text("SELECT review FROM website_builds WHERE id=:id"), {"id": build_id}).scalar_one()
            self.assertEqual(stored["stage"], "PUSHED")
            self.assertNotIn("original_snapshot", stored)
            self.assertNotIn("pages", stored["source"])
            self.assertEqual(connection.scalar(text("SELECT count(*) FROM customers")), 1)
