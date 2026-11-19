from unittest.mock import patch

from app.build_progress import BuildProgress
from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteSourceResource
from app.source_audit_archive import owned_audit_directory, write_audit_file
from app.source_audit_execution import prepare_original_audit
from integration.source_audit_fixture import original_audit_fixture
from integration.support import IntegrationCase


class OriginalArchiveResumeCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, self.requests, _ = original_audit_fixture(self)

    def test_killed_export_retains_its_identity_and_resumes_partial_temporary_files_without_replacing_secured_bytes(self):
        resource = database.session.query(WebsiteSourceResource).one()

        def interrupt(directory, identifier, build_id, digest):
            root = owned_audit_directory(directory, identifier)
            pending = root / (resource.sha256 + ".body.pending")
            pending.write_bytes(resource.content[:12])
            pending.chmod(0o640)
            raise KeyboardInterrupt

        with patch("app.source_audit_execution.publish_original_archive", side_effect=interrupt), self.assertRaises(KeyboardInterrupt):
            prepare_original_audit(self.progress)
        restarted = BuildProgress({"build_id": self.build.id})
        identifier = restarted.state["original_audit"]["id"]
        with self.assertRaises(JobDeferred):
            prepare_original_audit(restarted)
        self.assertEqual(restarted.state["original_audit"]["id"], identifier)
        root = self.requests / (identifier + ".original")
        self.assertEqual((root / (resource.sha256 + ".body")).read_bytes(), resource.content)
        self.assertFalse(list(root.glob("*.pending")))
        write_audit_file(root / (resource.sha256 + ".body"), resource.content)
        with self.assertRaisesRegex(ValueError, "verändert"):
            write_audit_file(root / (resource.sha256 + ".body"), b"changed")

    def test_export_does_not_follow_or_remove_a_foreign_pending_symlink(self):
        path = self.requests / "index.json"
        target = self.requests / "other"
        target.write_bytes(b"untouched")
        pending = path.with_name("index.json.pending")
        pending.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "fremde Datei"):
            write_audit_file(path, b"archive")
        self.assertTrue(pending.is_symlink())
        self.assertEqual(target.read_bytes(), b"untouched")
        self.assertFalse(path.exists())
