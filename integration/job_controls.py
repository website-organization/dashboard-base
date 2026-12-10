import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from flask import g
from sqlalchemy import select

from app.build_artifact_files import write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.build_progress import BuildAlreadyRunning, JobLeaseLost
from app.database import database
from app.job_cleanup import cleanup_cancelled_jobs
from app.job_process import check_process_job
from app.models import Job, WebsiteBuild
from app.queue import claim, finish
from app.runner_commands import run_command
from integration.inventory_fixtures import InventoryCase


class JobControlCases(InventoryCase):
    def jobs(self):
        customer = self.customer(1, ordered=False)
        build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
        running = Job(
            kind="BUILD",
            payload={"build_id": build.id},
            status="RUNNING",
            deduplication_key="control-build",
            lease_token="own",
            lease_until=datetime.now(UTC) + timedelta(minutes=2),
        )
        preview = Job(kind="PREVIEW", payload={"build_id": build.id}, status="PENDING", deduplication_key="control-preview")
        database.session.add_all([running, preview])
        database.session.commit()
        return build, running, preview

    def control(self, job, action, status=200):
        response = self.admin_client.post(f"/api/jobs/{job.id}/{action}", headers=self.headers)
        self.assertEqual(response.status_code, status, response.json)
        database.session.expire_all()
        return response

    def test_pause_fences_the_whole_workflow_until_manual_resume_and_preserves_files(self):
        build, running, preview = self.jobs()
        directory = build_artifact_directory(build.id)
        write_artifact_file(directory / "own.txt", b"keep")
        envelope = {"id": running.id, "token": "own"}
        self.control(running, "pause")
        waiting = self.get("/api/jobs", view="WAITING")
        self.assertEqual(waiting["total"], 1)
        self.assertTrue(waiting["items"][0]["paused"])
        self.assertTrue(running.paused and preview.paused)
        self.assertIsNone(claim())
        g.job_envelope = envelope
        with self.assertRaises(JobLeaseLost):
            check_process_job()
        g.pop("job_envelope")
        finish(envelope)
        self.assertEqual(running.status, "PENDING")
        self.assertTrue((directory / "own.txt").exists())
        self.control(running, "resume")
        self.assertFalse(running.paused or preview.paused)
        self.assertEqual(claim()["id"], running.id)

    def test_automatic_waiting_cannot_be_manually_started_and_controls_require_admin_and_csrf(self):
        _, running, preview = self.jobs()
        running.status = "DONE"
        database.session.commit()
        self.control(running, "resume", 409)
        self.assertEqual(claim()["id"], preview.id)
        self.assertEqual(self.client.post(f"/api/jobs/{running.id}/pause").status_code, 401)
        self.assertEqual(self.admin_client.post(f"/api/jobs/{running.id}/pause").status_code, 403)
        self.assertEqual(self.freelancer_client.post(f"/api/jobs/{running.id}/pause", headers=self.freelancer_headers).status_code, 403)

    def test_cancel_goes_to_history_and_cleanup_waits_for_writer_then_removes_only_owned_files(self):
        build, running, preview = self.jobs()
        directory = build_artifact_directory(build.id)
        write_artifact_file(directory / "manifest.json", json.dumps({"version": 1, "build_id": build.id, "records": {}}).encode())
        write_artifact_file(directory / "own.txt", b"remove")
        final = directory.parent / "finale_vorschau"
        final.mkdir(mode=0o700)
        write_artifact_file(final / "index.html", b"own final")
        write_artifact_file(directory.parent / "finale_vorschau.json", json.dumps({"build_id": build.id}).encode())
        other = directory.parent / "aenderung_999"
        other.mkdir(mode=0o700)
        write_artifact_file(other / "keep.txt", b"keep")
        self.control(running, "cancel")
        self.assertEqual((running.status, preview.status), ("CANCELLED", "CANCELLED"))
        history = self.get("/api/jobs", view="HISTORY")["items"]
        self.assertEqual(len(history), 1)
        self.assertTrue(history[0]["cleanup_pending"])
        with patch("app.job_cleanup.build_lock", side_effect=BuildAlreadyRunning()):
            cleanup_cancelled_jobs()
        self.assertTrue(directory.exists())
        cleanup_cancelled_jobs()
        database.session.expire_all()
        self.assertTrue(running.data_cleaned and preview.data_cleaned)
        self.assertFalse(directory.exists() or final.exists())
        self.assertTrue((other / "keep.txt").exists())
        self.get(f"/api/jobs/{running.id}", compact="true")
        self.assertFalse(directory.exists())
        self.assertIsNone(claim())
        self.control(running, "resume", 409)

    def test_cleanup_refuses_foreign_manifests_and_symlinked_directories(self):
        build, running, _ = self.jobs()
        directory = build_artifact_directory(build.id)
        write_artifact_file(directory / "manifest.json", json.dumps({"build_id": build.id + 1}).encode())
        self.control(running, "cancel")
        cleanup_cancelled_jobs()
        self.assertTrue(directory.exists())
        self.assertFalse(database.session.get(Job, running.id).data_cleaned)
        (directory / "manifest.json").unlink()
        shutil.rmtree(directory)
        outside = self.directory / "outside"
        outside.mkdir()
        (outside / "keep.txt").write_text("keep")
        directory.symlink_to(outside, target_is_directory=True)
        for job in database.session.scalars(select(Job)):
            job.wait_reason = None
        database.session.commit()
        cleanup_cancelled_jobs()
        self.assertTrue((outside / "keep.txt").exists())
        self.assertFalse(database.session.get(Job, running.id).data_cleaned)

    def test_cancel_interrupts_the_actual_tool_process_and_terminates_it(self):
        _, running, _ = self.jobs()
        self.control(running, "cancel")
        g.job_envelope = {"id": running.id, "token": "own"}
        processes = []
        original = subprocess.Popen

        def create(*args, **kwargs):
            process = original(*args, **kwargs)
            processes.append(process)
            return process

        with patch("app.runner_commands.subprocess.Popen", side_effect=create), self.assertRaises(JobLeaseLost):
            run_command([sys.executable, "-c", "import time; time.sleep(30)"], self.directory, os.environ.copy())
        g.pop("job_envelope")
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())
