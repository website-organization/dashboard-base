import json
import logging
import shutil
import threading

from sqlalchemy import and_, or_, select

from app.build_artifact_files import read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.build_progress import BuildAlreadyRunning, build_lock
from app.database import database
from app.job_preview_cleanup import cleanup_build_preview
from app.job_report_history import archive_build_report
from app.models import Job, JobLog, WebsiteBuild
from app.runner_commands import RunnerCommandError
from app.website_publication import PublicationUnavailable

logger = logging.getLogger(__name__)


def remove_owned_directory(path):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Bereinigung darf keinen verknüpften Pfad entfernen.")
    if path.exists():
        shutil.rmtree(path)


def cleanup_build(build):
    with build_lock(build.id):
        archive_build_report(build)
        directory = build_artifact_directory(build.id, create=False)
        manifest = directory / "manifest.json"
        if manifest.exists() and json.loads(read_artifact_file(manifest, maximum=manifest.stat().st_size)).get("build_id") != build.id:
            raise ValueError("Arbeitsverzeichnis gehört zu einem anderen Auftrag.")
        cleanup_build_preview(build)
        final = directory.parent / "finale_vorschau.json"
        if final.exists() and json.loads(read_artifact_file(final)).get("build_id") == build.id:
            remove_owned_directory(directory.parent / "finale_vorschau")
            final.unlink()
        remove_owned_directory(directory)
        remaining = list(directory.parent.glob("aenderung_*"))
        if not (directory.parent / "initiale_vorschau_erstellung").exists() and not remaining:
            remove_owned_directory(directory.parent / ".git")


def cleanup_cancelled_jobs():
    identifiers = list(
        database.session.scalars(
            select(Job.id)
            .where(
                or_(
                    and_(Job.status == "CANCELLED", Job.last_error == "MANUAL_CANCEL"),
                    and_(Job.status.in_(["FAILED", "COMPLETED", "CANCELLED"]), Job.wait_reason == "CLEANUP_REQUESTED"),
                ),
                Job.data_cleaned.is_(False),
                or_(Job.wait_reason.is_(None), Job.wait_reason.not_in(["DELETE_REQUESTED", "DELETE_FAILED"])),
                or_(Job.wait_reason.is_(None), Job.wait_reason != "CLEANUP_FAILED"),
            )
            .order_by(Job.id)
            .limit(20)
        )
    )
    database.session.rollback()
    for identifier in identifiers:
        try:
            job = database.session.scalar(
                select(Job)
                .where(Job.id == identifier, Job.status.in_(["CANCELLED", "FAILED"]))
                .with_for_update(skip_locked=True)
                .execution_options(populate_existing=True)
            )
            if job is None or job.data_cleaned is not False:
                database.session.rollback()
                continue
            build = (
                database.session.get(WebsiteBuild, job.payload["build_id"])
                if job.kind in {"BUILD", "PREVIEW"}
                else (database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.update_request_id == job.payload["update_request_id"])))
            )
            if build:
                cleanup_build(build)
            job.data_cleaned = True
            job.wait_reason = None
            database.session.add(JobLog(job_id=job.id, event="DATA_CLEANED"))
            database.session.commit()
        except BuildAlreadyRunning:
            database.session.rollback()
        except (OSError, ValueError, KeyError, RunnerCommandError, PublicationUnavailable) as error:
            database.session.rollback()
            job = database.session.get(Job, identifier)
            if job is not None:
                job.wait_reason = "CLEANUP_FAILED"
                database.session.add(JobLog(job_id=identifier, event="CLEANUP_FAILED:" + type(error).__name__))
                database.session.commit()
            logger.error("Auftragsbereinigung %s fehlgeschlagen: %s", identifier, type(error).__name__)


def start_job_cleanup(application):
    def run():
        while True:
            try:
                with application.app_context():
                    from app.job_deletion import delete_requested_jobs

                    delete_requested_jobs()
                    cleanup_cancelled_jobs()
            except Exception as error:
                logger.error("Auftragsbereinigung nicht verfügbar: %s", type(error).__name__)
            threading.Event().wait(2)

    threading.Thread(target=run, name="cancelled-job-cleanup", daemon=True).start()
