import json
import time
from contextlib import suppress
from types import SimpleNamespace

from sqlalchemy import select

from app.admin_change_identity import admin_change_job_id, website_code_directory
from app.build_artifact_files import read_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.job_deferred import JobDeferred
from app.models import Job
from app.preview_approval_state import latest_build
from app.runner_commands import command_environment
from app.website_project_preview import ensure_project_preview, project_preview_process, project_preview_ready


def restore_project_preview(customer):
    build = latest_build(customer) if customer else None
    if build is None or not (build.review_summary or {}).get("independent_website") or build.status == "PUSHED":
        return False
    change_job = admin_change_job_id(build.id)
    job = (
        database.session.get(Job, change_job)
        if change_job
        else database.session.scalar(
            select(Job).where(Job.kind == "BUILD", Job.payload["build_id"].astext == str(build.id)).order_by(Job.id.desc()).limit(1)
        )
    )
    if (
        job is None
        or job.status == "CANCELLED"
        or job.data_cleaned
        or job.wait_reason in {"CLEANUP_REQUESTED", "CLEANUP_FAILED", "DELETE_REQUESTED", "DELETE_FAILED"}
    ):
        return False
    directory = build_artifact_directory(build.id, create=False)
    path, site = directory / "vite.json", directory / "website-code"
    if change_job:
        site = website_code_directory(directory)
    if not path.is_file() or site.is_symlink() or not (site / "package.json").is_file():
        return False
    record = json.loads(read_artifact_file(path))
    manifest = json.loads(read_artifact_file(directory / "manifest.json"))
    if record.get("build_id") != build.id or record.get("slug") != customer.slug or manifest.get("build_id") != build.id:
        return False
    if project_preview_process(site, record) and project_preview_ready(record):
        return True
    if job.status in {"PENDING", "RUNNING"}:
        return False
    home = directory / ".runner-home"
    home.mkdir(mode=0o700, exist_ok=True)
    progress = SimpleNamespace(build_id=build.id, state={"pipeline": {"round": manifest.get("round", 1)}})
    repository = SimpleNamespace(
        workspace=SimpleNamespace(directory=directory), site=site, root=site, slug=customer.slug, environment=command_environment(home)
    )
    with suppress(JobDeferred):
        ensure_project_preview(progress, repository)
    record = json.loads(read_artifact_file(path))
    for _ in range(40):
        if not project_preview_process(site, record):
            return False
        if project_preview_ready(record):
            return True
        time.sleep(0.1)
    return False
