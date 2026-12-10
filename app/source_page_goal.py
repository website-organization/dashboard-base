from urllib.parse import urlsplit

from app.build_artifact_files import artifact_directory
from app.build_artifact_layout import phase_artifact_directory, private_artifact_directory
from app.database import database
from app.job_deferred import JobDeferred
from app.source_audit_execution import prepare_original_audit
from app.source_booklet_archive import prepare_linked_booklets
from app.source_errors import SourceFunctionUnavailable, SourceUnavailable
from app.source_model_archive import prepare_model_viewer_documents
from app.source_model_assets import prepare_model_assets
from app.source_model_labels import prepare_model_labels
from app.source_page_browser import prepare_page_document_browser
from app.source_page_groups import canonical_goal_owner
from app.source_page_progress import SourcePageProgress
from app.source_process import collect_public_source
from app.source_resource_preparation import prepare_source_resources
from app.source_snapshot import store_source_snapshot
from app.source_umap_backup import prepare_missing_umap_backups


def page_capture_directory(build_id, number, key):
    phase = phase_artifact_directory(artifact_directory(build_id), number, 1)
    parent = private_artifact_directory(phase / "unterseiten")
    return private_artifact_directory(parent / key)


def run_source_page_goal(coordinator, key):
    from flask import g

    with coordinator.application.app_context():
        if coordinator.envelope:
            g.job_envelope = coordinator.envelope
        progress = SourcePageProgress(coordinator, key)
        goal = coordinator.goals[key]
        number = progress.state.get("pipeline", {}).get("round", 1)
        directory = page_capture_directory(progress.build_id, number, key)
        try:
            if goal["step"] == 0:
                progress.verify()
                source = collect_public_source(goal["url"], archive_directory=directory, single_page=True)
                with coordinator.lock:
                    existing = coordinator.discovery_source()
                if existing["pages"]:
                    origin, target = urlsplit(existing["source_url"]), urlsplit(source["source_url"])
                    if (origin.scheme, origin.hostname, origin.port) != (target.scheme, target.hostname, target.port):
                        raise SourceUnavailable("Verknüpfte Seite verlässt die freigegebene Website")
                if not source["pages"]:
                    progress.save("SOURCE_CAPTURE", source=source)
                    with coordinator.lock:
                        goal["status"] = "UNAVAILABLE"
                        coordinator.save()
                    return
                snapshot = store_source_snapshot(progress.build_id, source, directory)
                progress.save("SOURCE_CAPTURE", source=source, original_snapshot=snapshot)
                progress.finish_step(1)
            with coordinator.lock:
                owner = canonical_goal_owner(coordinator.goals, key)
                if owner:
                    status = owner[1]["status"]
                    goal["status"] = status if status in {"COMPLETED", "FAILED"} else "DEFERRED"
                    if status == "COMPLETED":
                        goal["step"] = 4
                    if status == "FAILED":
                        goal["error"] = "Erfassung des gemeinsamen Weiterleitungsziels fehlgeschlagen"
                    coordinator.save()
                    return 3 if goal["status"] == "DEFERRED" else None
            if goal["step"] == 1:
                prepare_source_resources(progress, directory)
                prepare_missing_umap_backups(progress)
                prepare_linked_booklets(progress, directory)
                prepare_model_viewer_documents(progress, directory)
                prepare_model_assets(progress)
                prepare_model_labels(progress)
                progress.finish_step(2)
            if goal["step"] == 2:
                prepare_page_document_browser(progress, directory, "booklet")
                prepare_page_document_browser(progress, directory, "model")
                progress.finish_step(3)
            if goal["step"] == 3:
                prepare_original_audit(progress)
                progress.finish_step(4)
            with coordinator.lock:
                goal["status"] = "COMPLETED"
                coordinator.save()
        except JobDeferred as error:
            database.session.rollback()
            with coordinator.lock:
                goal["status"] = "DEFERRED"
                coordinator.save()
            return error.delay
        except (SourceUnavailable, SourceFunctionUnavailable, OSError, ValueError, TypeError, KeyError) as error:
            database.session.rollback()
            with coordinator.lock:
                goal.update(status="FAILED", error=str(error)[:2000])
                coordinator.save()
        finally:
            try:
                if goal["status"] != "RUNNING":
                    coordinator.persist("page", key)
            finally:
                database.session.remove()
