import os
import re
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from types import SimpleNamespace

from sqlalchemy import select

from app.build_artifact_files import artifact_manifest, write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.job_report_files import report_file_sizes
from app.models import Job, WebsiteBuild
from app.website_pipeline_state import initial_pipeline, pipeline_phase
from integration.inventory_fixtures import InventoryCase


class JobOverviewLatencyCases(InventoryCase):
    def setUp(self):
        super().setUp()
        customer = self.customer(1, ordered=False)
        self.build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        self.build.commit_sha, self.build.status = None, "SOURCE_CAPTURE"
        progress = SimpleNamespace(state={"independent_website": True, "pipeline": initial_pipeline(6)})
        progress.save = lambda stage, **values: progress.state.update(values, stage=stage)
        pipeline_phase(progress, 0)
        self.build.review = progress.state
        self.job = Job(kind="BUILD", payload={"build_id": self.build.id}, status="RUNNING", deduplication_key="own-fast-overview")
        database.session.add(self.job)
        database.session.commit()

    def test_list_initial_details_and_phase_overview_read_last_checkpoint_while_writer_is_busy(self):
        locked, release = Event(), Event()
        build_id, job_id, admin_id = self.build.id, self.job.id, self.admin.id

        def writer():
            with self.application.app_context(), artifact_manifest(build_id, write=True):
                locked.set()
                self.assertTrue(release.wait(15))

        def reader():
            client = self.application.test_client()
            with client.session_transaction() as session:
                session["user_id"] = admin_id
            listing = client.get("/api/jobs?view=RUNNING")
            self.assertEqual(listing.status_code, 200)
            self.assertEqual(listing.json["items"][0]["id"], job_id)
            details = client.get(f"/api/jobs/{job_id}?compact=true")
            self.assertEqual(details.status_code, 200)
            self.assertIsNotNone(details.json["acceptance_summary"])
            overview = client.get(f"/api/jobs/{job_id}/acceptance-report?round=1&compact=true")
            self.assertEqual(overview.status_code, 200)
            self.assertTrue(overview.json["rounds"][0]["phases"])

        with ThreadPoolExecutor(max_workers=2) as executor:
            writing = executor.submit(writer)
            self.assertTrue(locked.wait(5))
            reading = executor.submit(reader)
            try:
                reading.result(timeout=5)
                self.assertFalse(writing.done())
            finally:
                release.set()
            writing.result(timeout=5)

    def test_fast_file_measurement_keeps_exact_storage_scope_and_ignores_links(self):
        root = build_artifact_directory(self.build.id, create=False)
        phase = root / "phase_1"
        phase.mkdir(mode=0o700, exist_ok=True)
        write_artifact_file(phase / "visible.txt", b"own report bytes")
        write_artifact_file(phase / ".hidden", b"excluded")
        write_artifact_file(phase / "active.lock", b"excluded")
        website = phase / "website-code"
        website.mkdir(mode=0o700)
        write_artifact_file(website / "site.tsx", b"excluded website")
        (phase / "external").symlink_to(self.directory)
        expected = (root / "manifest.json").stat().st_size
        excluded = {"website", "website-code", "node_modules", ".git", ".runner-home"}
        for directory in root.iterdir():
            if not re.fullmatch(r"(?:phase|schleife)_\d+(?:_[a-z]+)?", directory.name) or directory.is_symlink():
                continue
            for parent, folders, names in os.walk(directory, followlinks=False):
                folders[:] = [name for name in folders if name not in excluded and not (Path(parent) / name).is_symlink()]
                for name in names:
                    metadata = (Path(parent) / name).lstat()
                    if not name.startswith(".") and not name.endswith(".lock") and stat.S_ISREG(metadata.st_mode):
                        expected += metadata.st_size
        self.assertEqual(report_file_sizes([self.build.id]), {self.build.id: expected})
